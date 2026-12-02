"""HTTP for the literature providers: one budget, pacing, bounded retries, keys in headers only (spec: Network)."""
from __future__ import annotations

import http.client
import json
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request

UA = "searching-literature/1.0 (+https://github.com/daniel-locatelli/skills)"
REQUEST_TIMEOUT_S = 20.0
BUDGET_S = 120.0
MIN_LEFT_S = 1.0
RETRY_AFTER_CAP_S = 10.0
NO_RETRY_AFTER_WAIT_S = 5.0   # Semantic Scholar often sends 429 without the header
NO_RETRY_AFTER_RETRIES = 3    # with a key, where about half of the requests get through; without one: 1
SERVER_RETRY_WAIT_S = 2.0
HOSTS = {"openalex": "api.openalex.org", "semantic_scholar": "api.semanticscholar.org", "arxiv": "export.arxiv.org"}
# provider -> (environment variable, header, header value template)
KEYS = {"openalex": ("OPENALEX_API_KEY", "Authorization", "Bearer {}"),
        "semantic_scholar": ("SEMANTIC_SCHOLAR_API_KEY", "x-api-key", "{}")}
SPACING_S = {"semantic_scholar": 1.0}   # a Semantic Scholar key allows 1 request per second


class ProviderError(Exception):
    status = "failed"

    def __init__(self, reason: str):
        super().__init__(reason)
        self.reason = reason


class Failed(ProviderError):
    status = "failed"


class Refused(ProviderError):
    status = "refused"


class NotFound(ProviderError):
    status = "not_found"


class LookupFailed(Exception):
    """The run has nothing to report: exit 1 with 'lookup failed: <reason>'."""


class Budget:
    """Best-effort provider network budget on a monotonic clock."""

    def __init__(self, seconds: float = BUDGET_S, clock=time.monotonic):
        self.clock = clock
        self.deadline = clock() + seconds

    def left(self) -> float:
        return self.deadline - self.clock()


def transport(req: urllib.request.Request, timeout: float) -> tuple[int, dict, bytes]:
    """One HTTP exchange. Tests replace this function."""
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.status, dict(resp.headers.items()), resp.read()
    except urllib.error.HTTPError as e:
        try:
            return e.code, dict(e.headers.items()) if e.headers else {}, b""
        finally:
            e.close()


def header(headers: dict, name: str):
    """Case-insensitive header lookup (HTTP header names are case-insensitive)."""
    wanted = name.lower()
    for key, value in headers.items():
        if key.lower() == wanted:
            return value
    return None


def retry_after(value) -> float | None:
    """Seconds from a numeric Retry-After; None when missing or an HTTP date."""
    if value is None or not re.fullmatch(r"\s*\d+(\.\d+)?\s*", str(value)):
        return None
    return float(value)


class Http:
    def __init__(self, budget: Budget, sleep=time.sleep, env=None):
        self.budget = budget
        self.sleep = sleep
        self.env = os.environ if env is None else env
        self.last_sent: dict[str, float] = {}
        self.requests = 0

    def _key(self, provider: str) -> str | None:
        """The provider's key with surrounding whitespace stripped; None when absent or blank."""
        spec = KEYS.get(provider)
        if spec is None:
            return None
        return (self.env.get(spec[0]) or "").strip() or None

    def key_set(self, provider: str) -> bool:
        return self._key(provider) is not None

    def _can_wait(self, seconds: float) -> bool:
        return self.budget.left() - seconds >= MIN_LEFT_S

    def _pace(self, provider: str) -> None:
        gap = SPACING_S.get(provider)
        if gap is None or provider not in self.last_sent:
            return
        wait = self.last_sent[provider] + gap - self.budget.clock()
        if wait > 0:
            if not self._can_wait(wait):
                raise Failed("time budget")
            self.sleep(wait)

    def request(self, provider: str, path: str, params=None) -> urllib.request.Request:
        url = f"https://{HOSTS[provider]}{path}"
        if params:
            url += "?" + urllib.parse.urlencode(params)
        req = urllib.request.Request(url, headers={"User-Agent": UA})
        key = self._key(provider)
        if key is not None:
            # a key outside printable ASCII is never sent, and its text never reaches an error
            if not all(0x21 <= ord(c) <= 0x7E for c in key):
                raise Failed("invalid API key")
            # unredirected: urllib does not copy it onto a redirected request
            req.add_unredirected_header(KEYS[provider][1], KEYS[provider][2].format(key))
        return req

    def get(self, provider: str, path: str, params=None) -> bytes:
        for attempt in range(NO_RETRY_AFTER_RETRIES + 1):
            self._pace(provider)
            left = self.budget.left()
            if left < MIN_LEFT_S:
                raise Failed("time budget")
            req = self.request(provider, path, params)
            try:
                status, headers, body = transport(req, min(REQUEST_TIMEOUT_S, left))
            except (OSError, http.client.HTTPException):
                self.last_sent[provider] = self.budget.clock()
                if attempt == 0 and self._can_wait(SERVER_RETRY_WAIT_S):
                    self.sleep(SERVER_RETRY_WAIT_S)
                    continue
                raise Failed("network error") from None
            self.requests += 1
            self.last_sent[provider] = self.budget.clock()
            if status == 200:
                return body
            if status == 404:
                raise NotFound("not found")
            if status == 429:
                value = header(headers, "Retry-After")
                wait = NO_RETRY_AFTER_WAIT_S if value is None else retry_after(value)
                retries = NO_RETRY_AFTER_RETRIES if value is None and self.key_set(provider) else 1
                if attempt < retries and wait is not None and wait <= RETRY_AFTER_CAP_S and self._can_wait(wait):
                    self.sleep(wait)
                    continue
                raise Refused("HTTP 429")
            if status in (401, 403):
                raise Failed("key rejected" if self.key_set(provider) else f"HTTP {status}")
            if status >= 500 and attempt == 0 and self._can_wait(SERVER_RETRY_WAIT_S):
                self.sleep(SERVER_RETRY_WAIT_S)
                continue
            raise Failed(f"HTTP {status}")
        raise Failed("retries exhausted")

    def get_json(self, provider: str, path: str, params=None):
        body = self.get(provider, path, params)
        try:
            return json.loads(body)
        except ValueError:
            raise Failed("unexpected response") from None
