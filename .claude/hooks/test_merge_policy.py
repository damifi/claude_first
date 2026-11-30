"""Tests for the auto-merge policy. Run from backend/: `uv run pytest ../.claude/hooks`."""

import json
from pathlib import Path

import merge_policy
import pytest
from git_guard import check_command
from merge_policy import (
    PullRequest,
    check_merge,
    load_pull_request,
    parse_risk,
    risk_on_main,
)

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


# --- loaders (GitHub / git calls faked at `_run`) ------------------------------------------

PR_VIEW = {
    "state": "OPEN",
    "isDraft": False,
    "baseRefName": "main",
    "headRefName": HEAD,
    "changedFiles": 2,
}


class FakeRun:
    """Stands in for `merge_policy._run`: answers by program and subcommand, records calls."""

    def __init__(self, answers: dict[str, str | Exception]) -> None:
        self.answers = answers
        self.calls: list[list[str]] = []

    def __call__(self, command: list[str], _cwd: Path, timeout: float) -> str:
        self.calls.append(command)
        answer = self.answers[" ".join(command[:2])]
        if isinstance(answer, Exception):
            raise answer
        return answer


def files_listing(*entries: dict[str, str | None]) -> str:
    return "\n".join(json.dumps(e) for e in entries) + "\n"


def install(monkeypatch: pytest.MonkeyPatch, answers: dict[str, str | Exception]) -> FakeRun:
    fake = FakeRun(answers)
    monkeypatch.setattr(merge_policy, "_run", fake)
    return fake


def test_load_pull_request_maps_fields_and_paginates(monkeypatch: pytest.MonkeyPatch) -> None:
    fake = install(
        monkeypatch,
        {
            "gh pr": json.dumps(PR_VIEW),
            "gh api": files_listing(
                {"filename": "backend/tests/test_x.py", "previous_filename": None},
                {"filename": TASK_FILE},
            ),
        },
    )
    pr = load_pull_request("28", CWD)
    assert pr == PullRequest(
        state="OPEN",
        draft=False,
        base="main",
        head=HEAD,
        files=("backend/tests/test_x.py", TASK_FILE),
    )
    api_call = next(c for c in fake.calls if c[:2] == ["gh", "api"])
    assert "--paginate" in api_call
    assert any("pulls/28/files" in part for part in api_call)


def test_renamed_file_includes_its_old_path(monkeypatch: pytest.MonkeyPatch) -> None:
    install(
        monkeypatch,
        {
            "gh pr": json.dumps({**PR_VIEW, "changedFiles": 1}),
            "gh api": files_listing(
                {
                    "filename": "backend/src/backend/x.py",
                    "previous_filename": "backend/src/backend/migrations/versions/0001.py",
                }
            ),
        },
    )
    pr = load_pull_request("28", CWD)
    assert "backend/src/backend/migrations/versions/0001.py" in pr.files

    def load_risk(_task_file: str, _cwd: Path) -> str:
        return "low"

    reason = check_merge(["28", "--auto", "--squash"], CWD, lambda _n, _c: pr, load_risk)
    assert reason is not None and "migrations" in reason


def test_incomplete_file_list_raises(monkeypatch: pytest.MonkeyPatch) -> None:
    install(
        monkeypatch,
        {
            "gh pr": json.dumps({**PR_VIEW, "changedFiles": 150}),
            "gh api": files_listing({"filename": "backend/tests/test_x.py"}),
        },
    )
    with pytest.raises(RuntimeError, match="1 of 150"):
        load_pull_request("28", CWD)


def test_gh_failure_propagates_so_the_hook_blocks(monkeypatch: pytest.MonkeyPatch) -> None:
    install(monkeypatch, {"gh pr": RuntimeError("gh: not logged in")})
    with pytest.raises(RuntimeError):
        check_command("gh pr merge 28 --auto --squash", CWD, lambda _cwd: "main")


def test_risk_on_main_fetches_before_reading(monkeypatch: pytest.MonkeyPatch) -> None:
    fake = install(
        monkeypatch,
        {"git fetch": "", "git show": "---\nid: T-019\nrisk: low\n---\n"},
    )
    assert risk_on_main(TASK_FILE, CWD) == "low"
    assert [c[:2] for c in fake.calls] == [["git", "fetch"], ["git", "show"]]
    assert fake.calls[0][-2:] == ["origin", "main"]
    assert fake.calls[1][-1] == f"origin/main:{TASK_FILE}"


def test_risk_on_main_is_none_when_the_task_is_not_on_main(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    install(monkeypatch, {"git fetch": "", "git show": RuntimeError("path not in tree")})
    assert risk_on_main(TASK_FILE, CWD) is None


def test_risk_on_main_fetch_failure_propagates(monkeypatch: pytest.MonkeyPatch) -> None:
    install(monkeypatch, {"git fetch": RuntimeError("network down")})
    with pytest.raises(RuntimeError):
        risk_on_main(TASK_FILE, CWD)
