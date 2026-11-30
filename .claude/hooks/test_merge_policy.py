"""Tests for the auto-merge policy. Run from backend/: `uv run pytest ../.claude/hooks`."""

from pathlib import Path

import pytest
from git_guard import check_command
from merge_policy import PullRequest, check_merge, parse_risk

CWD: Path = Path(".")
HEAD = "task/T-019-chunking-function"
TASK_FILE = "tasks/T-019-chunking-function.md"


def make_pr(
    files: tuple[str, ...] = ("backend/src/backend/chunking.py", "backend/tests/test_x.py"),
    *,
    state: str = "OPEN",
    draft: bool = False,
    base: str = "main",
    head: str = HEAD,
) -> PullRequest:
    return PullRequest(state=state, draft=draft, base=base, head=head, files=files)


def check(args: str, pr: PullRequest | None = None, risk: str | None = "low") -> str | None:
    def load_pr(_number: str, _cwd: Path) -> PullRequest:
        return pr or make_pr()

    def load_risk(task_file: str, _cwd: Path) -> str | None:
        assert task_file == f"tasks/{(pr or make_pr()).head.removeprefix('task/')}.md"
        return risk

    return check_merge(args.split(), CWD, load_pr, load_risk)


def no_network(*_args: object) -> PullRequest:
    raise AssertionError("must be rejected before loading the PR")


# --- command form ------------------------------------------------------------------------


def test_low_risk_task_pr_may_arm_auto_merge() -> None:
    assert check("28 --auto --squash") is None


def test_flag_order_does_not_matter() -> None:
    assert check("--squash 28 --auto") is None


def test_disable_auto_is_always_allowed() -> None:
    assert check_merge(["28", "--disable-auto"], CWD, no_network, no_network) is None


@pytest.mark.parametrize(
    "args",
    [
        "28",
        "28 --squash",
        "28 --merge",
        "28 --auto",
        "28 --auto --merge",
        "28 --auto --squash --admin",
        "28 --admin --squash",
        "28 --auto --squash --delete-branch",
        "28 --auto --squash -b x",
        "--auto --squash",
        "task/T-019-chunking-function --auto --squash",
        "28 29 --auto --squash",
    ],
)
def test_other_forms_are_blocked_without_looking_up_the_pr(args: str) -> None:
    assert check_merge(args.split(), CWD, no_network, no_network) is not None


# --- PR and task checks ------------------------------------------------------------------


@pytest.mark.parametrize("risk", ["normal", None, "Low", "low-ish"])
def test_task_without_low_risk_on_main_is_blocked(risk: str | None) -> None:
    reason = check("28 --auto --squash", risk=risk)
    assert reason is not None and "human" in reason


@pytest.mark.parametrize(
    "pr",
    [
        make_pr(state="MERGED"),
        make_pr(state="CLOSED"),
        make_pr(draft=True),
        make_pr(base="develop"),
        make_pr(head="chore/auto-merge-low-risk"),
        make_pr(head="main"),
    ],
)
def test_pr_not_eligible_is_blocked(pr: PullRequest) -> None:
    assert check("28 --auto --squash", pr=pr) is not None


@pytest.mark.parametrize(
    "path",
    [
        "backend/src/backend/migrations/versions/0002_chunks.py",
        "backend/pyproject.toml",
        "backend/uv.lock",
        "frontend/package.json",
        "frontend/package-lock.json",
        "frontend/playwright.config.ts",
        ".claude/hooks/git_guard.py",
        ".claude/settings.json",
        ".github/workflows/ci.yml",
        "scripts/pytest-fresh-db.sh",
        "docker-compose.yml",
        "CLAUDE.md",
        "docs/PRODUCT.md",
        "tasks/T-020-embedder-fastembed.md",
        "backend/src/backend_evil/x.py",
    ],
)
def test_pr_touching_files_outside_low_risk_area_is_blocked(path: str) -> None:
    pr = make_pr(files=("backend/src/backend/chunking.py", path))
    reason = check("28 --auto --squash", pr=pr)
    assert reason is not None and path in reason


def test_own_task_file_and_app_code_are_allowed() -> None:
    files = (
        TASK_FILE,
        "backend/src/backend/chunking.py",
        "backend/tests/test_chunking.py",
        "frontend/src/App.tsx",
        "frontend/src/App.test.tsx",
        "frontend/e2e/upload.spec.ts",
    )
    assert check("28 --auto --squash", pr=make_pr(files=files)) is None


# --- integration with git_guard ----------------------------------------------------------


@pytest.mark.parametrize(
    "command",
    [
        "gh pr merge 28 --admin --squash",
        'bash -c "gh pr merge 28 --squash"',
        "git status && gh pr merge 28 --merge",
    ],
)
def test_git_guard_blocks_manual_merges(command: str) -> None:
    assert check_command(command, CWD, lambda _cwd: "task/T-019-x") is not None


def test_git_guard_allows_disable_auto() -> None:
    assert check_command("gh pr merge 28 --disable-auto", CWD, lambda _cwd: "main") is None


# --- front matter ------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("---\nid: T-1\nrisk: low\n---\n", "low"),
        ("---\nrisk: normal   # low | normal\n---\n", "normal"),
        ("---\nid: T-1\n---\nrisk: low\n", None),
        ("id: T-1\nrisk: low\n", None),
        ("---\nid: T-1\n---\n", None),
        ("", None),
    ],
)
def test_parse_risk_reads_front_matter_only(text: str, expected: str | None) -> None:
    assert parse_risk(text) == expected
