import pytest


@pytest.fixture(autouse=True)
def _never_launch_the_real_zotero(monkeypatch):
    """zot.py starts Zotero when its port refuses; no test may start the real one."""
    monkeypatch.setenv("ZOTERO_AUTOLAUNCH", "0")
