import urllib.request

import pytest

import lit_net
from lit_net import Budget, Failed, Http, NotFound, Refused


def test_ok_json(net, http):
    net.route("api.openalex.org/works", {"a": 1})
    assert http.get_json("openalex", "/works", {"search": "x y"}) == {"a": 1}
    assert net.urls() == ["https://api.openalex.org/works?search=x+y"]
    assert net.calls[0].get_header("User-agent") == lit_net.UA


def test_404_is_not_found(net, http):
    with pytest.raises(NotFound):
        http.get("openalex", "/works/doi:10.1/x")


def test_malformed_json_is_failed(net, http):
    net.route("/works", b"<html>")
    with pytest.raises(Failed, match="unexpected response"):
        http.get_json("openalex", "/works")


def test_429_short_retry_after_retries_once(net, http, clock):
    calls = iter([(429, {"Retry-After": "3"}, b""), (200, {}, b"{}")])
    lit_net.transport = lambda req, timeout: next(calls)
    assert http.get_json("openalex", "/works") == {}
    assert clock.slept == [3.0]


@pytest.mark.parametrize("value", ["60", None, "Wed, 21 Oct 2026 07:28:00 GMT"])
def test_429_long_missing_or_date_retry_after_is_refused_without_sleep(net, http, clock, value):
    net.route("/works", status=429, headers={"Retry-After": value} if value else {})
    with pytest.raises(Refused, match="HTTP 429"):
        http.get("openalex", "/works")
    assert clock.slept == []


def test_5xx_retries_once_after_2s_then_fails(net, http, clock):
    net.route("/works", status=503)
    with pytest.raises(Failed, match="HTTP 503"):
        http.get("openalex", "/works")
    assert clock.slept == [2.0]
    assert len(net.calls) == 2


def test_network_error_is_failed_with_fixed_reason(net, http):
    net.route("/works", status=OSError("connect to secret-host failed"))
    with pytest.raises(Failed) as e:
        http.get("openalex", "/works")
    assert e.value.reason == "network error"


def test_401_with_key_is_key_rejected(net, clock):
    h = Http(Budget(clock=clock), sleep=clock.sleep, env={"OPENALEX_API_KEY": "k-123"})
    net.route("/works", status=401)
    with pytest.raises(Failed, match="key rejected"):
        h.get("openalex", "/works")


def test_keys_travel_in_unredirected_headers_only(net, clock):
    env = {"OPENALEX_API_KEY": "oa-SECRET", "SEMANTIC_SCHOLAR_API_KEY": "ss-SECRET"}
    h = Http(Budget(clock=clock), sleep=clock.sleep, env=env)
    net.route("api.openalex.org", {}).route("api.semanticscholar.org", {})
    h.get("openalex", "/works", {"search": "q"})
    h.get("semantic_scholar", "/graph/v1/paper/search", {"query": "q"})
    oa, ss = net.calls
    assert oa.get_header("Authorization") == "Bearer oa-SECRET"
    assert ss.get_header("X-api-key") == "ss-SECRET"
    assert oa.get_header("X-api-key") is None and ss.get_header("Authorization") is None
    assert all("SECRET" not in u for u in net.urls())
    assert "Authorization" not in oa.headers  # unredirected, so urllib never copies it onto a redirect


def test_redirect_to_another_host_drops_the_key(clock):
    h = Http(Budget(clock=clock), env={"OPENALEX_API_KEY": "oa-SECRET"})
    req = h.request("openalex", "/works")
    new = urllib.request.HTTPRedirectHandler().redirect_request(req, None, 302, "Found", {}, "https://evil.example/w")
    assert new.get_header("Authorization") is None


def test_semantic_scholar_requests_are_spaced_one_second(net, http, clock):
    net.route("api.semanticscholar.org", {})
    http.get("semantic_scholar", "/a")
    http.get("semantic_scholar", "/b")
    assert clock.slept == [1.0]


def test_budget_exhausted_sends_nothing(net, http, clock):
    net.route("/works", {})
    clock.t = 119.5
    with pytest.raises(Failed, match="time budget"):
        http.get("openalex", "/works")
    assert net.calls == []


def test_request_timeout_is_capped_by_time_left(clock, monkeypatch):
    seen = []
    monkeypatch.setattr(lit_net, "transport", lambda req, timeout: seen.append(timeout) or (200, {}, b"{}"))
    h = Http(Budget(clock=clock), sleep=clock.sleep)
    clock.t = 110.0
    h.get("openalex", "/works")
    assert seen == [10.0]


def test_retry_that_would_overshoot_budget_is_refused(net, http, clock):
    net.route("/works", status=429, headers={"Retry-After": "5"})
    clock.t = 116.0
    with pytest.raises(Refused):
        http.get("openalex", "/works")
    assert clock.slept == []
