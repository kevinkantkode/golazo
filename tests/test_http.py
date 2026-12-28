from pathlib import Path

import pytest
import requests

from golazo.data import http
from golazo.errors import GolazoError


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


PASSING = [
    Reply(503), Reply(500), Reply(429), requests.ConnectionError("refused"), requests.Timeout("slow"),
    requests.exceptions.ChunkedEncodingError("cut off"),
]


@pytest.mark.parametrize("failure", PASSING, ids=lambda f: getattr(f, "status_code", type(f).__name__))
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


@pytest.mark.parametrize("status", [400, 403, 404])
def test_any_other_status_is_tried_once(monkeypatch, status):
    left = answers(monkeypatch, Reply(status), Reply(200, b"x"))
    with pytest.raises(GolazoError, match=rf"^https://example\.test/a: HTTP {status}$"):
        http._fetch("https://example.test/a")
    assert len(left) == 1


def test_it_waits_before_each_new_try_and_not_after_the_last(monkeypatch):
    waits: list[float] = []
    monkeypatch.setattr("golazo.data.http.time.sleep", waits.append)
    monkeypatch.setattr("golazo.data.http.RETRY_SECONDS", 7.0)
    answers(monkeypatch, *[Reply(503)] * 3)
    with pytest.raises(GolazoError):
        http._fetch("https://example.test/a")
    assert [wait for wait in waits if wait] == [7.0, 7.0]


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
