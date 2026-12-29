import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from types import SimpleNamespace

import pytest
import requests

from golazo import __version__
from golazo.data import http
from golazo.errors import GolazoError

# Read before the no_network fixture sets it to zero.
PACE_SECONDS = http.PACE_SECONDS


def test_get_json_parses(web):
    web.add("example.test/a", b'{"x": 1}')
    assert http.get_json("https://example.test/a") == {"x": 1}


def test_get_text_strips_byte_order_mark(web):
    web.add("example.test/t", "\ufeffDiv,Date\n".encode())
    assert http.get_text("https://example.test/t") == "Div,Date\n"


def test_cache_serves_the_second_call(web):
    web.add("example.test/a", b'{"x": 1}')
    http.get_json("https://example.test/a", cache=True)
    http.get_json("https://example.test/a", cache=True)
    assert len(web.calls) == 1


def test_without_cache_every_call_fetches(web):
    web.add("example.test/a", b'{"x": 1}')
    http.get_json("https://example.test/a")
    http.get_json("https://example.test/a")
    assert len(web.calls) == 2


class Reply:
    def __init__(self, status_code: int, content: bytes = b""):
        self.status_code, self.content = status_code, content


def answers(monkeypatch, *each: Reply | Exception) -> list[Reply | Exception]:
    """Gives one of them to each request. What is left at the end was never asked for."""
    left = list(each)

    def get(*args, **kwargs):
        answer = left.pop(0)
        if isinstance(answer, Exception):
            raise answer
        return answer

    monkeypatch.setattr("golazo.data.http.requests.get", get)
    return left


def tls_fault(cause: str) -> requests.exceptions.SSLError:
    """With the text that requests gives it."""
    return requests.exceptions.SSLError(
        "HTTPSConnectionPool(host='example.test', port=443): Max retries exceeded with url: /a"
        f" (Caused by SSLError({cause}))"
    )


CERTIFICATE = tls_fault(
    "SSLCertVerificationError(1, '[SSL: CERTIFICATE_VERIFY_FAILED] certificate verify failed:"
    " self-signed certificate (_ssl.c:1035)')"
)
PASSING = {
    "503": Reply(503),
    "500": Reply(500),
    "429": Reply(429),
    "refused": requests.ConnectionError("refused"),
    "timeout": requests.Timeout("slow"),
    "cut off": requests.exceptions.ChunkedEncodingError("cut off"),
    "closed in the handshake": tls_fault(
        "SSLEOFError(8, '[SSL: UNEXPECTED_EOF_WHILE_READING] EOF occurred in violation of protocol (_ssl.c:1035)')"
    ),
    "TLS alert": tls_fault("SSLError(1, '[SSL: TLSV1_ALERT_INTERNAL_ERROR] tlsv1 alert internal error (_ssl.c:1035)')"),
}


@pytest.mark.parametrize("failure", PASSING.values(), ids=PASSING.keys())
def test_a_failure_that_can_pass_is_tried_again(monkeypatch, failure):
    left = answers(monkeypatch, failure, failure, Reply(200, b"x"), Reply(200, b"y"))
    assert http._fetch("https://example.test/a") == b"x"
    assert len(left) == 1


@pytest.mark.parametrize("failure, reason", [(Reply(503), "HTTP 503"), (requests.Timeout("slow"), "slow")])
def test_the_third_failure_is_the_last(monkeypatch, failure, reason):
    left = answers(monkeypatch, *[failure] * 3, Reply(200, b"x"))
    with pytest.raises(GolazoError) as err:
        http._fetch("https://example.test/a")
    assert str(err.value) == (
        f"https://example.test/a: {reason} (tried 3 times);"
        " the site or the connection is down, try again in a few minutes"
    )
    assert len(left) == 1


@pytest.mark.parametrize(
    "status, hint",
    [
        (400, ""),
        (403, "; the site refuses this connection, try again later or from another network"),
        (404, "; the site has nothing at this address"),
    ],
)
def test_any_other_status_is_tried_once(monkeypatch, status, hint):
    left = answers(monkeypatch, Reply(status), Reply(200, b"x"))
    with pytest.raises(GolazoError) as err:
        http._fetch("https://example.test/a")
    assert str(err.value) == f"https://example.test/a: HTTP {status}{hint}"
    assert len(left) == 1


@pytest.mark.parametrize(
    "failure, fault, advice",
    [
        (CERTIFICATE, "the site's certificate was not accepted", "REQUESTS_CA_BUNDLE"),
        (requests.exceptions.ProxyError("403 Forbidden"), "the proxy did not let the request through", "HTTPS_PROXY"),
    ],
)
def test_a_certificate_or_proxy_fault_is_tried_once(monkeypatch, failure, fault, advice):
    left = answers(monkeypatch, failure, Reply(200, b"x"))
    with pytest.raises(GolazoError) as err:
        http._fetch("https://example.test/a")
    message = str(err.value)
    assert message.startswith(f"https://example.test/a: {fault} ({failure}); ") and advice in message
    assert "try again in a few minutes" not in message
    assert len(left) == 1


def test_it_waits_before_each_new_try_and_not_after_the_last(monkeypatch):
    waits: list[float] = []
    monkeypatch.setattr("golazo.data.http.time.sleep", waits.append)
    monkeypatch.setattr("golazo.data.http.RETRY_SECONDS", 7.0)
    answers(monkeypatch, *[Reply(503)] * 3)
    with pytest.raises(GolazoError):
        http._fetch("https://example.test/a")
    assert [wait for wait in waits if wait] == [7.0, 7.0]


def test_a_request_names_the_tool_and_does_not_wait_for_ever(monkeypatch):
    asked = []
    monkeypatch.setattr(
        "golazo.data.http.requests.get", lambda *args, **kwargs: asked.append((args, kwargs)) or Reply(200, b"x")
    )
    http._fetch("https://example.test/a")
    [(args, kwargs)] = asked
    assert args == ("https://example.test/a",)
    assert kwargs == {"headers": {"User-Agent": f"golazo/{__version__}"}, "timeout": 30}


def test_requests_are_a_quarter_of_a_second_apart(monkeypatch):
    clock, asked_at = [100.0], []

    def sleep(seconds):
        clock[0] += seconds

    def get(*args, **kwargs):
        asked_at.append(clock[0])
        clock[0] += took.pop(0)
        return Reply(200, b"x")

    monkeypatch.setattr("golazo.data.http.time", SimpleNamespace(sleep=sleep, monotonic=lambda: clock[0]))
    monkeypatch.setattr("golazo.data.http.requests.get", get)
    monkeypatch.setattr("golazo.data.http.PACE_SECONDS", PACE_SECONDS)
    monkeypatch.setattr("golazo.data.http._last_request", float("-inf"))
    # The second waits for the rest of it. The third does not wait: the second took longer than that.
    took = [0.125, 2.0, 0.0]
    for _ in range(3):
        http._fetch("https://example.test/a")
    assert asked_at == [100.0, 100.25, 102.25]


def test_threads_keep_the_pace_together(monkeypatch):
    asked_at = []

    def get(*args, **kwargs):
        asked_at.append(time.monotonic())
        return Reply(200, b"x")

    monkeypatch.setattr("golazo.data.http.requests.get", get)
    monkeypatch.setattr("golazo.data.http.PACE_SECONDS", 0.03)
    monkeypatch.setattr("golazo.data.http._last_request", float("-inf"))
    with ThreadPoolExecutor(6) as pool:
        list(pool.map(http._fetch, ["https://example.test/a"] * 6))
    assert max(asked_at) - min(asked_at) > 4 * 0.03


def test_a_working_directory_that_is_gone_is_a_golazo_error(web, monkeypatch):
    def gone():
        raise FileNotFoundError("no working directory")

    monkeypatch.delenv("GOLAZO_CACHE")
    monkeypatch.setattr(Path, "cwd", gone)
    with pytest.raises(GolazoError, match=r"^https://example\.test/a: cache: no working directory$"):
        http.get_text("https://example.test/a", cache=True)


def test_invalid_json_is_a_golazo_error(web):
    web.add("example.test/a", b"<html>")
    with pytest.raises(GolazoError, match="example.test/a"):
        http.get_json("https://example.test/a")


def test_unpatched_fetch_is_refused():
    with pytest.raises(AssertionError, match="network call in a test"):
        http._fetch("https://example.test/a")


def test_a_bad_json_body_is_not_kept_in_the_cache(web):
    web.add("example.test/a", b"<html>")
    with pytest.raises(GolazoError):
        http.get_json("https://example.test/a", cache=True)
    web.add("example.test/a", b'{"x": 1}')
    assert http.get_json("https://example.test/a", cache=True) == {"x": 1}


def test_text_that_is_not_utf8_is_a_golazo_error(web):
    web.add("example.test/t", b"Div,\xe9")
    with pytest.raises(GolazoError, match="example.test/t"):
        http.get_text("https://example.test/t")


def test_a_network_setup_failure_is_not_blamed_on_the_cache(monkeypatch):
    def fail(*args, **kwargs):
        raise OSError("no CA bundle")

    monkeypatch.setattr("golazo.data.http.requests.get", fail)
    with pytest.raises(GolazoError, match=r"^https://example\.test/a: no CA bundle$"):
        http.get_text("https://example.test/a", cache=True)


def test_forget_makes_the_next_call_fetch_again(web):
    web.add("example.test/t", b"<html>")
    http.get_text("https://example.test/t", cache=True)
    http.forget("https://example.test/t")
    web.add("example.test/t", b"Div,Date\n")
    assert http.get_text("https://example.test/t", cache=True) == "Div,Date\n"
    assert len(web.calls) == 2
