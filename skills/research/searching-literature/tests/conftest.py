import json
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "scripts"))
sys.path.insert(0, str(HERE))

try:
    import lit_net
except ImportError:  # Task 1 runs before lit_net exists
    lit_net = None


def fixture(name: str) -> bytes:
    return (HERE / "fixtures" / name).read_bytes()


class FakeNet:
    """Stands in for lit_net.transport: the first route whose fragment is in the URL answers."""

    def __init__(self):
        self.routes = []
        self.calls = []

    def route(self, fragment, body=None, status=200, headers=None):
        if body is None:
            body = b""
        elif not isinstance(body, (bytes, bytearray)):
            body = json.dumps(body).encode()
        self.routes.append((fragment, status, headers or {}, bytes(body)))
        return self

    def __call__(self, req, timeout):
        self.calls.append(req)
        for fragment, status, headers, body in self.routes:
            if fragment in req.full_url:
                if isinstance(status, Exception):
                    raise status
                return status, headers, body
        return 404, {}, b""

    def urls(self):
        return [r.full_url for r in self.calls]


class Clock:
    def __init__(self):
        self.t = 0.0
        self.slept = []

    def __call__(self):
        return self.t

    def sleep(self, seconds):
        self.slept.append(seconds)
        self.t += seconds


@pytest.fixture(autouse=True)
def _clean_env(monkeypatch):
    monkeypatch.delenv("OPENALEX_API_KEY", raising=False)
    monkeypatch.delenv("SEMANTIC_SCHOLAR_API_KEY", raising=False)
    monkeypatch.setenv("ZOTERO_AUTOLAUNCH", "0")


@pytest.fixture
def net(monkeypatch):
    fake = FakeNet()
    monkeypatch.setattr(lit_net, "transport", fake)
    return fake


@pytest.fixture
def clock():
    return Clock()


@pytest.fixture
def http(net, clock):
    return lit_net.Http(lit_net.Budget(clock=clock), sleep=clock.sleep)


def pytest_configure(config):
    config.addinivalue_line("markers", "live: hits the real APIs; run with LIT_LIVE=1")
