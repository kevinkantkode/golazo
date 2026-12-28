import pytest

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


def test_bad_status_names_the_url(monkeypatch):
    class Reply:
        status_code = 503
        content = b""

    monkeypatch.setattr("golazo.data.http.requests.get", lambda *a, **k: Reply())
    with pytest.raises(GolazoError, match=r"example\.test/a.*503"):
        http._fetch("https://example.test/a")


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
