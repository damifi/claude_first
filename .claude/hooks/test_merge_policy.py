"""Tests for the auto-merge policy. Run from backend/: `uv run pytest ../.claude/hooks`.

`conftest.py` replaces the real GitHub/git lookups; tests here pass fakes or patch `_run`."""

import json
from pathlib import Path

import merge_policy
import pytest
from git_guard import check_command
from merge_policy import (
    PullRequest,
    auto_merge_armed,
    check_merge,
    check_push_target,
    load_pull_request,
    parse_front_matter,
    task_on_main,
)

CWD: Path = Path(".")
HEAD = "task/T-019-chunking-function"
TASK_FILE = "tasks/T-019-chunking-function.md"
LOW_READY = {"id": "T-019", "status": "ready", "risk": "low"}


def make_pr(
    files: tuple[str, ...] = ("backend/src/backend/chunking.py", "backend/tests/test_x.py"),
    *,
    state: str = "OPEN",
    draft: bool = False,
    cross_repo: bool = False,
    base: str = "main",
    head: str = HEAD,
) -> PullRequest:
    return PullRequest(
        state=state, draft=draft, cross_repo=cross_repo, base=base, head=head, files=files
    )


def check(
    args: str, pr: PullRequest | None = None, task: dict[str, str] | None = LOW_READY
) -> str | None:
    def load_pr(_number: str, _cwd: Path) -> PullRequest:
        return pr or make_pr()

    def load_task(task_file: str, _cwd: Path) -> dict[str, str] | None:
        assert task_file == f"tasks/{(pr or make_pr()).head.removeprefix('task/')}.md"
        return task

    return check_merge(args.split(), CWD, load_pr, load_task)


def no_network(*_args: object) -> PullRequest:
    raise AssertionError("must be rejected before loading the PR")


def on_branch(name: str | None):  # noqa: ANN201 - small test helper
    return lambda _cwd: name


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
        "28 --auto --squash -R o/r",
        "28 --auto --squash --repo=o/r",
        "--auto --squash",
        "task/T-019-chunking-function --auto --squash",
        "28 29 --auto --squash",
        "２８ --auto --squash",
    ],
)
def test_other_forms_are_blocked_without_looking_up_the_pr(args: str) -> None:
    assert check_merge(args.split(), CWD, no_network, no_network) is not None


# --- PR and task checks ------------------------------------------------------------------


@pytest.mark.parametrize("risk", ["normal", None, "Low", "low-ish"])
def test_task_without_low_risk_on_main_is_blocked(risk: str | None) -> None:
    task = {"status": "ready", **({"risk": risk} if risk else {})}
    reason = check("28 --auto --squash", task=task)
    assert reason is not None and "human" in reason


def test_task_missing_on_main_is_blocked() -> None:
    assert check("28 --auto --squash", task=None) is not None


@pytest.mark.parametrize("status", ["done", "blocked", "backlog", None])
def test_task_not_ready_on_main_is_blocked(status: str | None) -> None:
    task = {"risk": "low", **({"status": status} if status else {})}
    reason = check("28 --auto --squash", task=task)
    assert reason is not None and "status" in reason


@pytest.mark.parametrize(
    "pr",
    [
        make_pr(state="MERGED"),
        make_pr(state="CLOSED"),
        make_pr(draft=True),
        make_pr(cross_repo=True),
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
        "backend/src/backend/Migrations/versions/0002_chunks.py",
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
        "Backend/src/backend/x.py",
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


# --- integration with git_guard: merge ---------------------------------------------------


@pytest.mark.parametrize(
    "command",
    [
        "gh pr merge 28 --admin --squash",
        'bash -c "gh pr merge 28 --squash"',
        "git status && gh pr merge 28 --merge",
        # Flags between `pr` and `merge` must not hide the subcommand.
        "gh pr -R damifi/claude_first merge 28 --admin --squash",
        "gh pr --repo damifi/claude_first merge 28 --admin",
        "gh pr --repo=damifi/claude_first merge 28 --squash",
        "gh -R damifi/claude_first pr merge 28 --admin",
        "gh pr -R o/r merge 28 --auto --squash",
    ],
)
def test_git_guard_blocks_manual_merges(command: str) -> None:
    assert check_command(command, CWD, on_branch("task/T-019-x")) is not None


def test_git_guard_allows_disable_auto() -> None:
    assert check_command("gh pr merge 28 --disable-auto", CWD, on_branch("main")) is None


def test_git_guard_runs_the_arming_lookup(monkeypatch: pytest.MonkeyPatch) -> None:
    seen: list[str] = []

    def fake_arming(number: str, _cwd: Path) -> str | None:
        seen.append(number)
        return "blocked by lookup"

    monkeypatch.setattr(merge_policy, "check_arming", fake_arming)
    reason = check_command("gh pr merge 28 --auto --squash", CWD, on_branch("main"))
    assert reason == "blocked by lookup" and seen == ["28"]


@pytest.mark.parametrize(
    "command",
    [
        "gh pr merge 28 --auto --squash && gh pr merge 29 --auto --squash",
        "gh pr merge 28 --auto --squash; git push origin task/T-019-x",
        "git push origin task/T-019-x && git push origin task/T-020-y",
        'bash -c "gh pr merge 28 --auto --squash" && gh pr merge 28 --auto --squash',
    ],
)
def test_only_one_lookup_per_command_line(command: str) -> None:
    # conftest makes real lookups fail the test, so this proves none ran.
    reason = check_command(command, CWD, on_branch("task/T-019-x"))
    assert reason is not None and "one" in reason


def test_syntax_checks_run_before_any_lookup() -> None:
    reason = check_command(
        "gh pr merge 28 --auto --squash && git reset --hard", CWD, on_branch("x")
    )
    assert reason is not None and "reset" in reason


# --- integration with git_guard: pushing while armed ---------------------------------------


def armed(branches: set[str]):  # noqa: ANN201 - small test helper
    return lambda branch, _cwd: branch in branches


@pytest.mark.parametrize(
    ("command", "branch"),
    [
        ("git push origin task/T-019-x", "main"),
        ("git push -u origin task/T-019-x", "main"),
        ("git push origin HEAD", "task/T-019-x"),
        ("git push", "task/T-019-x"),
        ("git push origin feature:task/T-019-x", "feature"),
        ("git push origin refs/heads/task/T-019-x", "main"),
    ],
)
def test_push_to_task_branch_with_armed_pr_is_blocked(command: str, branch: str) -> None:
    reason = check_command(command, CWD, on_branch(branch), armed({"task/T-019-x"}))
    assert reason is not None and "--disable-auto" in reason


def test_push_to_task_branch_without_armed_pr_is_allowed() -> None:
    command = "git push -u origin task/T-019-x"
    assert check_command(command, CWD, on_branch("main"), armed(set())) is None


def test_push_of_two_task_branches_at_once_is_blocked() -> None:
    command = "git push origin task/T-019-x task/T-020-y"
    assert check_command(command, CWD, on_branch("main"), armed(set())) is not None


def test_push_to_non_task_branch_needs_no_lookup() -> None:
    def must_not_run(_branch: str, _cwd: Path) -> bool:
        raise AssertionError("no lookup for non-task branches")

    command = "git push -u origin chore/x"
    assert check_command(command, CWD, on_branch("main"), must_not_run) is None


def test_check_push_target_message() -> None:
    assert check_push_target("task/T-1-x", CWD, armed({"task/T-1-x"})) is not None
    assert check_push_target("task/T-1-x", CWD, armed(set())) is None


# --- front matter ------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("---\nid: T-1\nrisk: low\n---\n", {"id": "T-1", "risk": "low"}),
        ("---\nrisk: normal   # low | normal\n---\n", {"risk": "normal"}),
        ("---\nid: T-1\n---\nrisk: low\n", {"id": "T-1"}),
        ("id: T-1\nrisk: low\n", {}),
        ("---\nid: T-1\nrisk: low\n", {}),
        ("", {}),
    ],
)
def test_parse_front_matter_reads_front_matter_only(text: str, expected: dict[str, str]) -> None:
    assert parse_front_matter(text) == expected


# --- loaders (GitHub / git calls faked at `_run`) ------------------------------------------

PR_VIEW = {
    "state": "OPEN",
    "isDraft": False,
    "isCrossRepository": False,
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
        answer = self.answers[" ".join(command[:3] if command[0] == "gh" else command[:2])]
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
            "gh pr view": json.dumps({**PR_VIEW, "isCrossRepository": True}),
            "gh api --paginate": files_listing(
                {"filename": "backend/tests/test_x.py", "previous_filename": None},
                {"filename": TASK_FILE},
            ),
        },
    )
    pr = load_pull_request("28", CWD)
    assert pr == PullRequest(
        state="OPEN",
        draft=False,
        cross_repo=True,
        base="main",
        head=HEAD,
        files=("backend/tests/test_x.py", TASK_FILE),
    )
    api_call = next(c for c in fake.calls if c[:2] == ["gh", "api"])
    assert any("pulls/28/files" in part for part in api_call)


def test_renamed_file_includes_its_old_path(monkeypatch: pytest.MonkeyPatch) -> None:
    install(
        monkeypatch,
        {
            "gh pr view": json.dumps({**PR_VIEW, "changedFiles": 1}),
            "gh api --paginate": files_listing(
                {
                    "filename": "backend/src/backend/x.py",
                    "previous_filename": "backend/src/backend/migrations/versions/0001.py",
                }
            ),
        },
    )
    pr = load_pull_request("28", CWD)
    assert "backend/src/backend/migrations/versions/0001.py" in pr.files
    reason = check("28 --auto --squash", pr=pr)
    assert reason is not None and "migrations" in reason


def test_incomplete_file_list_raises(monkeypatch: pytest.MonkeyPatch) -> None:
    install(
        monkeypatch,
        {
            "gh pr view": json.dumps({**PR_VIEW, "changedFiles": 150}),
            "gh api --paginate": files_listing({"filename": "backend/tests/test_x.py"}),
        },
    )
    with pytest.raises(RuntimeError, match="1 of 150"):
        load_pull_request("28", CWD)


def test_gh_failure_propagates_so_the_hook_blocks(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(merge_policy, "load_pull_request", load_pull_request)
    install(monkeypatch, {"gh pr view": RuntimeError("gh: not logged in")})
    with pytest.raises(RuntimeError):
        check_command("gh pr merge 28 --auto --squash", CWD, on_branch("main"))


def test_task_on_main_fetches_before_reading(monkeypatch: pytest.MonkeyPatch) -> None:
    fake = install(
        monkeypatch,
        {"git fetch": "", "git show": "---\nid: T-019\nstatus: ready\nrisk: low\n---\n"},
    )
    assert task_on_main(TASK_FILE, CWD) == LOW_READY
    assert [c[:2] for c in fake.calls] == [["git", "fetch"], ["git", "show"]]
    assert fake.calls[0][-2:] == ["origin", "main"]
    assert fake.calls[1][-1] == f"origin/main:{TASK_FILE}"


def test_task_on_main_is_none_when_the_task_is_not_on_main(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    install(monkeypatch, {"git fetch": "", "git show": RuntimeError("path not in tree")})
    assert task_on_main(TASK_FILE, CWD) is None


def test_task_on_main_fetch_failure_propagates(monkeypatch: pytest.MonkeyPatch) -> None:
    install(monkeypatch, {"git fetch": RuntimeError("network down")})
    with pytest.raises(RuntimeError):
        task_on_main(TASK_FILE, CWD)


@pytest.mark.parametrize(
    ("listing", "expected"),
    [
        ([], False),
        ([{"number": 30, "autoMergeRequest": None}], False),
        ([{"number": 30, "autoMergeRequest": {"mergeMethod": "SQUASH"}}], True),
    ],
)
def test_auto_merge_armed_reads_open_prs_of_the_branch(
    monkeypatch: pytest.MonkeyPatch, listing: list[dict[str, object]], expected: bool
) -> None:
    fake = install(monkeypatch, {"gh pr list": json.dumps(listing)})
    assert auto_merge_armed("task/T-019-x", CWD) is expected
    assert fake.calls[0][fake.calls[0].index("--head") + 1] == "task/T-019-x"
    assert "open" in fake.calls[0]


def test_auto_merge_lookup_failure_propagates(monkeypatch: pytest.MonkeyPatch) -> None:
    install(monkeypatch, {"gh pr list": RuntimeError("gh: offline")})
    with pytest.raises(RuntimeError):
        auto_merge_armed("task/T-019-x", CWD)
