"""A PreToolUse hook that holds each worker of a run to the files it writes.

Claude Code gives the tool call as JSON on stdin. Exit 2 refuses the call, and the worker is shown
what was printed on stderr. A call from any other session or agent is let through, because the same
settings serve the sessions that work on the code.

It runs on whatever python3 the hook finds, with nothing installed. That can be the system's 3.9.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

# By the name in each worker's own definition. The skill gives a worker its output path, which no
# field of the call carries, so a worker is held to its names and not to the one path.
WRITES = {
    "gatherer": ("notes-home.md", "notes-away.md"),
    "match-reader": ("match-so-far.md",),
    "advocate": ("case-home.md", "case-away.md", "case-open.md", "case-tight.md"),
    "wildcard": ("wildcard.md",),
    "judge": ("rulings.md", "read.md"),
}


def refusal(call: dict[str, Any]) -> str | None:
    """Why the call is refused, or None."""
    worker = call.get("agent_type")
    names = WRITES.get(worker) if isinstance(worker, str) else None
    if names is None:
        return None
    # The run folders are where the session works, because `golazo open` makes them there. The call's
    # `cwd` says where that is. This script's own folder does not: in the desktop app a session in a
    # worktree runs the hooks of the main checkout.
    cwd, tool_input = call.get("cwd"), call.get("tool_input")
    target = tool_input.get("file_path") if isinstance(tool_input, dict) else None
    runs = (Path(cwd) / "runs").resolve() if isinstance(cwd, str) and cwd else None
    if runs and isinstance(target, str):
        # Both resolved, so that neither `..` nor a link leads out of the run folders, and so that
        # run folders the owner keeps behind a link are still found. The folder has to be there:
        # `golazo open` made it, and a link that leads back to itself is no folder on any Python.
        path = Path(target).resolve()
        if path.name in names and runs in path.parents and path.parent.is_dir():
            return None
    where = f"under {runs}" if runs else "of a session whose folder this call does not give"
    return f"a {worker} writes only {' or '.join(names)}, in a run folder {where}. Refused: {target}"


if __name__ == "__main__":
    # Status 2 is the one that refuses on every Claude Code. A traceback ends with 1, which only a
    # version that knows `onFailure` turns into a refusal.
    try:
        # As bytes, which json reads as UTF-8: the locale's encoding may be another.
        call = json.load(sys.stdin.buffer)
        reason = refusal(call) if isinstance(call, dict) else "the call is not a JSON object"
    # Not JSON or not UTF-8, nested too deep, or a path that Python 3.9 cannot resolve.
    except (ValueError, OSError, RuntimeError) as error:
        reason = f"the call cannot be checked: {error}"
    if reason:
        print(f"golazo: {reason}", file=sys.stderr)
        sys.exit(2)
