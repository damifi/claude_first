"""Auto-merge policy for `gh pr merge` and task-branch pushes, used by git_guard.py (stdlib only).

Agents never merge by hand. The one exception is arming GitHub auto-merge for a low-risk task:

    gh pr merge <number> --auto --squash --match-head-commit <sha>
        GitHub merges once the required checks pass; it refuses to arm if the head moved
    gh pr merge <number> --disable-auto
        always allowed: it only takes the arming back

Arming is allowed only when, checked deterministically here:
- `<sha>` is the PR's current head, the commit whose files are checked below,
- the PR is open, not a draft, not from a fork, targets `main` and comes from a
  `task/<id>-<slug>` branch,
- the task file `tasks/<id>-<slug>.md` on a freshly fetched origin/main (the human-approved
  plan, not the branch copy an agent could edit) has `risk: low` and `status: ready`
  (a finished task's branch name can't be reused),
- every changed file, including the old path of a renamed file, is application code or tests
  (ALLOWED_PREFIXES, minus migrations) or that task's own file.
GitHub keeps auto-merge armed when someone with write access pushes, so a push to a task branch
whose PR has auto-merge armed is blocked too: the checks above would not see the new commits.

Whether a change is low-risk in meaning (no API contract change etc.) is decided by the planner
and approved by the human; this module only makes sure the PR stays inside those bounds.
Every lookup failure raises, and `hooklib.run_guard` turns that into a block (fail closed).
"""

import json
import subprocess
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

MERGE_FORM = "`gh pr merge <number> --auto --squash --match-head-commit <sha>`"
SHA_FLAG = "--match-head-commit"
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
    cross_repo: bool
    base: str
    head: str
    head_oid: str
    files: tuple[str, ...]


@dataclass(frozen=True)
class MergeRequest:
    number: str
    arm: bool  # True: --auto --squash (needs the lookups); False: --disable-auto
    head_sha: str = ""  # --match-head-commit: GitHub refuses to arm if the head moved


PrLoader = Callable[[str, Path], PullRequest]
TaskLoader = Callable[[str, Path], dict[str, str] | None]
ArmedLoader = Callable[[str, Path], bool]


def parse_merge(args: list[str]) -> MergeRequest | str:
    """Check the form of `gh pr merge <args>` (no lookups). Returns the request or a reason."""
    shas: list[str] = []
    rest: list[str] = []
    i = 0
    while i < len(args):
        if args[i] == SHA_FLAG and i + 1 < len(args):
            shas.append(args[i + 1])
            i += 2
            continue
        if args[i].startswith(SHA_FLAG + "="):
            shas.append(args[i].split("=", 1)[1])
        else:
            rest.append(args[i])
        i += 1
    numbers = [a for a in rest if not a.startswith("-")]
    flags = sorted(a for a in rest if a.startswith("-"))
    if len(numbers) != 1 or not numbers[0].isascii() or not numbers[0].isdigit():
        return f"`gh pr merge` needs exactly one PR number. Only {MERGE_FORM} is allowed."
    if flags == ["--disable-auto"] and not shas:
        return MergeRequest(numbers[0], arm=False)
    if flags == ["--auto", "--squash"]:
        if len(shas) != 1 or not _is_sha(shas[0]):
            return (
                f"Arming needs the PR's current head commit: {MERGE_FORM} "
                "(full 40-character sha of the commit you pushed last: `git rev-parse HEAD`)."
            )
        return MergeRequest(numbers[0], arm=True, head_sha=shas[0])
    return (
        f"Merging PRs is the human's job. The only exception is {MERGE_FORM} "
        "for a `risk: low` task (no other flags: never `--admin` or `--repo`)."
    )


def _is_sha(value: str) -> bool:
    return len(value) == 40 and all(c in "0123456789abcdef" for c in value)


def check_arming(
    number: str,
    cwd: Path,
    load_pr: PrLoader | None = None,
    load_task: TaskLoader | None = None,
    *,
    head_sha: str,
) -> str | None:
    """Look up PR and task; return a block reason, or None if auto-merge may be armed.
    `head_sha` must be the head the files were read for; gh passes it to GitHub as
    `--match-head-commit`, so a push after this check makes the arming fail."""
    pr = (load_pr or load_pull_request)(number, cwd)
    if pr.state != "OPEN" or pr.draft:
        return f"PR #{number} is not an open, non-draft PR."
    if pr.head_oid != head_sha:
        return (
            f"PR #{number}'s head is `{pr.head_oid[:12]}`, not `{head_sha[:12]}`: "
            "read the current head and check again."
        )
    if pr.cross_repo:
        return f"PR #{number} comes from a fork."
    if pr.base != "main":
        return f"PR #{number} targets `{pr.base}`, not `main`."
    if not pr.head.startswith("task/"):
        return f"Auto-merge is only for task branches; PR #{number} comes from `{pr.head}`."
    task_file = f"tasks/{pr.head.removeprefix('task/')}.md"
    task = (load_task or task_on_main)(task_file, cwd) or {}
    risk, status = task.get("risk"), task.get("status")
    if risk != "low":
        return (
            f"`{task_file}` on origin/main has risk `{risk or 'missing'}`, not `low`: "
            "leave this PR for the human to merge."
        )
    if status != "ready":
        return f"`{task_file}` on origin/main has status `{status or 'missing'}`, not `ready`."
    outside = [f for f in pr.files if not _allowed(f, task_file)]
    if outside:
        listed = ", ".join(f"`{f}`" for f in outside[:5])
        return f"PR #{number} changes files outside the low-risk area ({listed}): human merge."
    return None


def check_merge(
    args: list[str], cwd: Path, load_pr: PrLoader | None = None, load_task: TaskLoader | None = None
) -> str | None:
    """Return a block reason for `gh pr merge <args>`, or None if it is allowed."""
    request = parse_merge(args)
    if isinstance(request, str):
        return request
    if not request.arm:
        return None
    return check_arming(request.number, cwd, load_pr, load_task, head_sha=request.head_sha)


def check_push_target(branch: str, cwd: Path, armed_of: ArmedLoader | None = None) -> str | None:
    """Block a push to a task branch whose open PR has auto-merge armed."""
    if (armed_of or auto_merge_armed)(branch, cwd):
        return (
            f"The PR of `{branch}` has auto-merge armed, so a push would merge unchecked. "
            "Run `gh pr merge <pr> --disable-auto` first."
        )
    return None


def _allowed(path: str, task_file: str) -> bool:
    if path == task_file:
        return True
    # Case-insensitive: on Windows `Migrations/` is the same folder as `migrations/`.
    lowered = path.lower()
    if lowered.startswith(FORBIDDEN_PREFIXES):
        return False
    return path.startswith(ALLOWED_PREFIXES)


def parse_front_matter(text: str) -> dict[str, str]:
    """Return the `key: value` pairs of a task file's front matter (comments stripped)."""
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return {}
    values: dict[str, str] = {}
    for line in lines[1:]:
        if line.strip() == "---":
            return values
        key, sep, value = line.partition(":")
        value = value.split("#", 1)[0].strip()
        if sep and value:
            values[key.strip()] = value
    return {}  # no closing `---`: not front matter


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
    fields = "state,isDraft,isCrossRepository,baseRefName,headRefName,headRefOid,changedFiles"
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
        cross_repo=bool(data["isCrossRepository"]),
        base=data["baseRefName"],
        head=data["headRefName"],
        head_oid=data["headRefOid"],
        files=tuple(files),
    )


def task_on_main(task_file: str, cwd: Path) -> dict[str, str] | None:
    """Return the task's front matter on the current origin/main (fetched first, so a change
    the human made on main counts), or None if the file doesn't exist there."""
    _run(["git", "fetch", "-q", "origin", "main"], cwd, timeout=8)
    try:
        text = _run(["git", "show", f"origin/main:{task_file}"], cwd, timeout=3)
    except RuntimeError:
        return None
    return parse_front_matter(text)


def auto_merge_armed(branch: str, cwd: Path) -> bool:
    """True if an open PR from `branch` has auto-merge armed. No PR: False."""
    out = _run(
        [
            "gh",
            "pr",
            "list",
            "--head",
            branch,
            "--state",
            "open",
            "--json",
            "number,autoMergeRequest",
        ],
        cwd,
        timeout=8,
    )
    return any(pr.get("autoMergeRequest") for pr in json.loads(out))
