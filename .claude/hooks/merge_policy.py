"""Auto-merge policy for `gh pr merge`, used by git_guard.py (stdlib only).

Agents never merge by hand. The one exception is arming GitHub auto-merge for a low-risk task:

    gh pr merge <number> --auto --squash     (GitHub merges once the required checks pass)
    gh pr merge <number> --disable-auto      (always allowed: it only takes the arming back)

Arming is allowed only when, checked deterministically here:
- the PR is open, not a draft, targets `main` and comes from a `task/<id>-<slug>` branch,
- the task file `tasks/<id>-<slug>.md` **on origin/main** (the human-approved plan, not the
  branch copy an agent could edit) has `risk: low` in its front matter,
- every changed file is application code or tests (ALLOWED_PREFIXES, minus migrations) or
  that task's own file.
Whether a change is low-risk in meaning (no API contract change etc.) is decided by the planner
and approved by the human; this check only makes sure the PR stays inside those bounds.
"""

import json
import subprocess
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

MERGE_FORM = "`gh pr merge <number> --auto --squash`"
ALLOWED_PREFIXES: tuple[str, ...] = (
    "backend/src/backend/",
    "backend/tests/",
    "frontend/src/",
    "frontend/e2e/",
)
FORBIDDEN_PREFIXES: tuple[str, ...] = ("backend/src/backend/migrations/",)


@dataclass(frozen=True)
class PullRequest:
    state: str
    draft: bool
    base: str
    head: str
    files: tuple[str, ...]


PrLoader = Callable[[str, Path], PullRequest]
RiskLoader = Callable[[str, Path], str | None]


def check_merge(
    args: list[str], cwd: Path, load_pr: PrLoader | None = None, load_risk: RiskLoader | None = None
) -> str | None:
    """Return a block reason for `gh pr merge <args>`, or None if it is allowed."""
    numbers = [a for a in args if not a.startswith("-")]
    flags = sorted(a for a in args if a.startswith("-"))
    if len(numbers) != 1 or not numbers[0].isdigit():
        return f"`gh pr merge` needs exactly one PR number. Only {MERGE_FORM} is allowed."
    number = numbers[0]
    if flags == ["--disable-auto"]:
        return None
    if flags != ["--auto", "--squash"]:
        return (
            f"Merging PRs is the human's job. The only exception is {MERGE_FORM} "
            "for a `risk: low` task (no other flags, never `--admin`)."
        )

    pr = (load_pr or load_pull_request)(number, cwd)
    if pr.state != "OPEN" or pr.draft:
        return f"PR #{number} is not an open, non-draft PR."
    if pr.base != "main":
        return f"PR #{number} targets `{pr.base}`, not `main`."
    if not pr.head.startswith("task/"):
        return f"Auto-merge is only for task branches; PR #{number} comes from `{pr.head}`."
    task_file = f"tasks/{pr.head.removeprefix('task/')}.md"
    risk = (load_risk or risk_on_main)(task_file, cwd)
    if risk != "low":
        return (
            f"`{task_file}` on origin/main has risk `{risk or 'missing'}`, not `low`: "
            "leave this PR for the human to merge."
        )
    outside = [f for f in pr.files if not _allowed(f, task_file)]
    if outside:
        listed = ", ".join(f"`{f}`" for f in outside[:5])
        return f"PR #{number} changes files outside the low-risk area ({listed}): human merge."
    return None


def _allowed(path: str, task_file: str) -> bool:
    if path == task_file:
        return True
    if path.startswith(FORBIDDEN_PREFIXES):
        return False
    return path.startswith(ALLOWED_PREFIXES)


def parse_risk(text: str) -> str | None:
    """Return the `risk:` value from a task file's front matter, or None."""
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return None
    for line in lines[1:]:
        if line.strip() == "---":
            break
        key, sep, value = line.partition(":")
        if sep and key.strip() == "risk":
            return value.split("#", 1)[0].strip() or None
    return None


def _run(command: list[str], cwd: Path, timeout: float) -> str:
    result = subprocess.run(
        command, cwd=cwd, capture_output=True, text=True, encoding="utf-8", timeout=timeout
    )
    if result.returncode != 0:
        raise RuntimeError(f"`{' '.join(command[:3])}` failed: {result.stderr.strip()[:200]}")
    return result.stdout


def load_pull_request(number: str, cwd: Path) -> PullRequest:
    """Load the PR from GitHub. Files come from the paginated files API (not capped at 100)
    and include a renamed file's old path, so a move out of a forbidden path is caught.
    Raises if the file list looks incomplete; the hook then blocks (fail closed)."""
    fields = "state,isDraft,baseRefName,headRefName,changedFiles"
    data = json.loads(_run(["gh", "pr", "view", number, "--json", fields], cwd, timeout=8))
    listing = _run(
        [
            "gh",
            "api",
            "--paginate",
            f"repos/{{owner}}/{{repo}}/pulls/{number}/files?per_page=100",
            "--jq",
            ".[] | {filename, previous_filename}",
        ],
        cwd,
        timeout=8,
    )
    entries = [json.loads(line) for line in listing.splitlines() if line.strip()]
    if len(entries) != data["changedFiles"]:
        raise RuntimeError(
            f"PR #{number} lists {len(entries)} of {data['changedFiles']} changed files"
        )
    files: list[str] = []
    for entry in entries:
        files.append(entry["filename"])
        if entry.get("previous_filename"):
            files.append(entry["previous_filename"])
    return PullRequest(
        state=data["state"],
        draft=bool(data["isDraft"]),
        base=data["baseRefName"],
        head=data["headRefName"],
        files=tuple(files),
    )


def risk_on_main(task_file: str, cwd: Path) -> str | None:
    """Return the task's risk on the current origin/main (fetched first, so a risk the human
    lowered on main counts), or None if the file doesn't exist there."""
    _run(["git", "fetch", "-q", "origin", "main"], cwd, timeout=8)
    try:
        text = _run(["git", "show", f"origin/main:{task_file}"], cwd, timeout=3)
    except RuntimeError:
        return None
    return parse_risk(text)
