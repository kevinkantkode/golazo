import hashlib
import json
import os
import time
from pathlib import Path
from typing import Any

import requests

from golazo import __version__
from golazo.errors import GolazoError

PACE_SECONDS = 0.25
ATTEMPTS = 3
RETRY_SECONDS = 2.0
# What can pass by itself within seconds. Any other failure would only be repeated.
PASSING = (
    requests.ConnectionError,
    requests.Timeout,
    requests.exceptions.ChunkedEncodingError,
)

_last_request = float("-inf")


def cache_dir() -> Path:
    override = os.environ.get("GOLAZO_CACHE")
    return Path(override) if override else Path.cwd() / ".cache" / "golazo"


def get_json(url: str, *, cache: bool = False) -> Any:
    try:
        return json.loads(_get(url, cache))
    except ValueError as exc:
        if cache:
            forget(url)
        raise GolazoError(f"{url}: not JSON") from exc


def get_text(url: str, *, cache: bool = False) -> str:
    try:
        return _get(url, cache).decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        if cache:
            forget(url)
        raise GolazoError(f"{url}: not UTF-8 text") from exc


def forget(url: str) -> None:
    """Drop the cached body, if any, when it turns out not to be what the caller asked for.

    An error page sent with status 200 would otherwise fail every later run.
    """
    try:
        _cache_path(url).unlink(missing_ok=True)
    except OSError as exc:
        raise GolazoError(f"{url}: cannot remove a bad body from the cache: {exc}") from exc


def _get(url: str, cache: bool) -> bytes:
    if not cache:
        return _fetch(url)
    try:
        path = _cache_path(url)
        if path.exists():
            return path.read_bytes()
        body = _fetch(url)
        path.parent.mkdir(parents=True, exist_ok=True)
        # The process id keeps two commands running at once off each other's partial file.
        partial = path.with_name(f"{path.name}.{os.getpid()}.tmp")
        partial.write_bytes(body)
        partial.replace(path)
    except OSError as exc:
        raise GolazoError(f"{url}: cache: {exc}") from exc
    return body


def _cache_path(url: str) -> Path:
    return cache_dir() / hashlib.sha256(url.encode()).hexdigest()


def _fetch(url: str) -> bytes:
    global _last_request
    failure = ""
    for attempt in range(ATTEMPTS):
        if attempt:
            time.sleep(RETRY_SECONDS)
        time.sleep(max(0.0, _last_request + PACE_SECONDS - time.monotonic()))
        _last_request = time.monotonic()
        try:
            reply = requests.get(url, headers={"User-Agent": f"golazo/{__version__}"}, timeout=30)
        except PASSING as exc:
            failure = str(exc)
            continue
        except OSError as exc:
            # RequestException is an OSError; a missing CA bundle raises a plain one.
            raise GolazoError(f"{url}: {exc}") from exc
        if reply.status_code == 200:
            return reply.content
        failure = f"HTTP {reply.status_code}"
        if reply.status_code != 429 and reply.status_code < 500:
            raise GolazoError(f"{url}: {failure}")
    raise GolazoError(
        f"{url}: {failure} (tried {ATTEMPTS} times);"
        " the site or the connection is down, try again in a few minutes"
    )
