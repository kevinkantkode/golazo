from pathlib import Path

import pytest

FIXTURES = Path(__file__).parent / "fixtures"


@pytest.fixture(autouse=True)
def no_network(monkeypatch, tmp_path):
    def refuse(*args, **kwargs):
        raise AssertionError(f"network call in a test: {args}")

    monkeypatch.setattr("golazo.data.http.requests.get", refuse)
    monkeypatch.setattr("golazo.data.http.PACE_SECONDS", 0.0)
    monkeypatch.setattr("golazo.data.http.RETRY_SECONDS", 0.0)
    monkeypatch.setattr("golazo.live.SETTLE_WAITS", (0.0, 0.0))
    monkeypatch.setenv("GOLAZO_CACHE", str(tmp_path / "cache"))


class Web:
    """Serves saved bodies by URL substring. The longest matching part wins."""

    def __init__(self):
        self.routes: dict[str, bytes] = {}
        self.calls: list[str] = []

    def add(self, part: str, body: str | bytes) -> None:
        self.routes[part] = body if isinstance(body, bytes) else (FIXTURES / body).read_bytes()

    def fetch(self, url: str) -> bytes:
        self.calls.append(url)
        hits = [part for part in self.routes if part in url]
        if not hits:
            raise AssertionError(f"unrouted url in a test: {url}")
        return self.routes[max(hits, key=len)]


@pytest.fixture
def web(monkeypatch):
    served = Web()
    monkeypatch.setattr("golazo.data.http._fetch", served.fetch)
    return served
