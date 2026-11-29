"""Shared helpers for the Claude Code hooks in this folder (stdlib only)."""

import json
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any


def read_input() -> dict[str, Any]:
    """Parse the hook input JSON from stdin."""
    return json.load(sys.stdin)


def deny(reason: str) -> None:
    """Block a PreToolUse call; the reason is shown to Claude."""
    output = {
        "hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": "deny",
            "permissionDecisionReason": reason,
        }
    }
    print(json.dumps(output))


def run_guard(name: str, guard: Callable[[dict[str, Any]], str | None]) -> None:
    """Run a PreToolUse guard and fail closed: any error blocks the call instead of
    letting it through (a crashing hook would otherwise not block anything)."""
    try:
        reason = guard(read_input())
    except Exception as exc:  # noqa: BLE001 - fail closed on anything
        deny(f"{name} hook failed ({type(exc).__name__}: {exc}); blocked to be safe.")
        return
    if reason:
        deny(f"{name} hook: {reason}")


def current_branch(cwd: str | Path) -> str | None:
    """Return the checked-out branch in `cwd`, or None if unknown (detached, not a repo)."""
    try:
        result = subprocess.run(
            ["git", "-C", str(cwd), "rev-parse", "--abbrev-ref", "HEAD"],
            capture_output=True,
            text=True,
            timeout=5,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    branch = result.stdout.strip()
    if result.returncode != 0 or not branch or branch == "HEAD":
        return None
    return branch
