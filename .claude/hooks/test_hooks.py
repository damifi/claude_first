"""Tests for the hooks. Run from backend/: `uv run pytest ../.claude/hooks`."""

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest
from auto_format import formatter_command
from edit_guard import check_edit
from git_guard import check_command

HOOKS_DIR: Path = Path(__file__).resolve().parent
PROJECT: Path = HOOKS_DIR.parent.parent


def on_branch(name: str | None):  # noqa: ANN201 - small test helper
    return lambda _cwd: name


# --- git_guard ---------------------------------------------------------------------------

BLOCKED = [
    "git reset --hard",
    "git reset -q --hard HEAD~1",
    "git reset HEAD file.py",
    "git -C backend reset --hard",
    "git -c core.pager=cat reset --hard",
    "git --no-pager merge main",
    "git merge --ff-only origin/main",
    "git rebase main",
    "git rebase -i HEAD~3",
    "git pull",
    "git pull --rebase",
    "git stash",
    "git stash pop",
    "git branch -D task/T-001-x",
    "git branch -f main HEAD",
    "git checkout -B main",
    "git switch -C main",
    "git clean -fd",
    "git push origin main",
    "git push origin HEAD:main",
    "git push origin task/x:main",
    "git push origin refs/heads/main",
    "git push origin task/x:refs/heads/main",
    "git push --force origin task/x",
    "git push -f origin task/x",
    "git push --force-with-lease origin task/x",
    "git push origin +task/x",
    "git push origin :task/x",
    "git push --delete origin task/x",
    "git push --mirror",
    "git push --all origin",
    "gh pr merge 12 --squash",
    "git status && git reset --hard",
    "git status; git rebase main",
    "echo hi | git merge x",
    "(cd backend && git reset --hard)",
    'bash -c "git reset --hard"',
    "sh -c 'git push origin main'",
    'eval "git rebase main"',
    "FOO=1 git reset --hard",
    "sudo git push origin main",
    "/usr/bin/git reset --hard",
    "git.exe reset --hard",
    'powershell -Command "git reset --hard"',
]

ALLOWED = [
    "git status",
    "git diff main...HEAD",
    "git log --oneline -5",
    "git add -A",
    'git commit -m "fix the merge of settings"',
    "git switch -c task/T-011-x",
    "git switch main",
    "git checkout -b task/T-011-x",
    "git pull --ff-only",
    "git fetch origin",
    "git branch -d task/T-001-x",
    "git stash list",
    "git merge-base main HEAD",
    "git push -u origin task/T-011-x",
    "git push origin task/T-011-x",
    "gh pr create --title x --body y",
    "gh pr view 11",
    "uv run pytest",
    "echo reset merge rebase",
    "git clean -n",
]


@pytest.mark.parametrize("command", BLOCKED)
def test_blocks_destructive_git(command: str) -> None:
    assert check_command(command, PROJECT, on_branch("task/T-011-x")) is not None


@pytest.mark.parametrize("command", ALLOWED)
def test_allows_safe_git(command: str) -> None:
    assert check_command(command, PROJECT, on_branch("task/T-011-x")) is None


@pytest.mark.parametrize("command", ["git push", "git push -u origin", "git push origin HEAD"])
def test_bare_push_blocked_on_main(command: str) -> None:
    assert check_command(command, PROJECT, on_branch("main")) is not None


@pytest.mark.parametrize("command", ["git push", "git push -u origin"])
def test_bare_push_blocked_when_branch_unknown(command: str) -> None:
    assert check_command(command, PROJECT, on_branch(None)) is not None


@pytest.mark.parametrize("command", ["git push", "git push -u origin", "git push origin HEAD"])
def test_bare_push_allowed_on_task_branch(command: str) -> None:
    assert check_command(command, PROJECT, on_branch("task/T-011-x")) is None


def test_unparseable_git_command_is_blocked() -> None:
    assert check_command('git commit -m "unbalanced', PROJECT, on_branch("x")) is not None


def test_unparseable_non_git_command_is_allowed() -> None:
    assert check_command('echo "unbalanced', PROJECT, on_branch("x")) is None


# --- edit_guard --------------------------------------------------------------------------


def test_main_session_on_task_branch_may_edit_tasks() -> None:
    path = str(PROJECT / "tasks" / "T-011-x.md")
    assert check_edit(path, PROJECT, "task/T-011-x", None) is None


@pytest.mark.parametrize(
    "relative", ["backend/src/backend/main.py", "frontend/src/App.tsx", "CLAUDE.md"]
)
def test_main_session_on_task_branch_may_not_edit_code(relative: str) -> None:
    reason = check_edit(str(PROJECT / relative), PROJECT, "task/T-011-x", None)
    assert reason is not None
    assert "implementer" in reason


def test_relative_path_is_resolved_against_project() -> None:
    assert check_edit("backend/x.py", PROJECT, "task/T-011-x", None) is not None


def test_subagent_on_task_branch_may_edit_code() -> None:
    path = str(PROJECT / "backend" / "x.py")
    assert check_edit(path, PROJECT, "task/T-011-x", "agent-123") is None


@pytest.mark.parametrize("branch", ["main", "harness/hooks", None])
def test_main_session_off_task_branch_is_unrestricted(branch: str | None) -> None:
    assert check_edit(str(PROJECT / "backend" / "x.py"), PROJECT, branch, None) is None


def test_files_outside_project_are_unrestricted(tmp_path: Path) -> None:
    assert check_edit(str(tmp_path / "memory.md"), PROJECT, "task/T-011-x", None) is None


# --- auto_format -------------------------------------------------------------------------


def test_python_file_uses_ruff_with_backend_config() -> None:
    result = formatter_command(str(PROJECT / "backend" / "src" / "backend" / "main.py"), PROJECT)
    assert result is not None
    argv, cwd = result
    assert argv[:5] == ["uv", "run", "--quiet", "ruff", "format"]
    assert str(PROJECT / "backend" / "pyproject.toml") in argv
    assert cwd == PROJECT / "backend"


@pytest.mark.parametrize("relative", ["frontend/src/App.tsx", "frontend/src/index.css"])
def test_frontend_file_uses_prettier(relative: str) -> None:
    result = formatter_command(str(PROJECT / relative), PROJECT)
    assert result is not None
    argv, cwd = result
    assert "--write" in argv
    assert any(a.endswith("prettier.cjs") for a in argv)
    assert cwd == PROJECT / "frontend"


@pytest.mark.parametrize(
    "relative", ["docs/ROADMAP.md", "frontend/node_modules/x/index.js", "frontend/dist/a.js"]
)
def test_other_files_are_not_formatted(relative: str) -> None:
    assert formatter_command(str(PROJECT / relative), PROJECT) is None


def test_file_outside_project_is_not_formatted(tmp_path: Path) -> None:
    assert formatter_command(str(tmp_path / "x.py"), PROJECT) is None


# --- end to end: hook protocol -----------------------------------------------------------


def _run_hook(script: str, payload: dict[str, object]) -> subprocess.CompletedProcess[str]:
    env = {**os.environ, "CLAUDE_PROJECT_DIR": str(PROJECT)}
    return subprocess.run(
        [sys.executable, str(HOOKS_DIR / script)],
        input=json.dumps(payload),
        capture_output=True,
        text=True,
        env=env,
        timeout=30,
    )


def test_git_guard_emits_deny_json() -> None:
    payload = {"tool_name": "Bash", "cwd": str(PROJECT), "tool_input": {"command": "git rebase x"}}
    result = _run_hook("git_guard.py", payload)
    assert result.returncode == 0, result.stderr
    output = json.loads(result.stdout)["hookSpecificOutput"]
    assert output["hookEventName"] == "PreToolUse"
    assert output["permissionDecision"] == "deny"
    assert "git rebase" in output["permissionDecisionReason"]


def test_git_guard_is_silent_when_allowed() -> None:
    payload = {"tool_name": "Bash", "cwd": str(PROJECT), "tool_input": {"command": "git status"}}
    result = _run_hook("git_guard.py", payload)
    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == ""


@pytest.mark.parametrize("script", ["git_guard.py", "edit_guard.py"])
def test_guards_fail_closed_on_bad_input(script: str) -> None:
    result = subprocess.run(
        [sys.executable, str(HOOKS_DIR / script)],
        input="not json",
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert result.returncode == 0, result.stderr
    output = json.loads(result.stdout)["hookSpecificOutput"]
    assert output["permissionDecision"] == "deny"
    assert "blocked to be safe" in output["permissionDecisionReason"]


def test_auto_format_formats_python_file(tmp_path: Path) -> None:
    # A file inside the project is needed; use a throwaway one under backend/.
    target = PROJECT / "backend" / f"_hook_format_probe_{os.getpid()}.py"
    target.write_text("x=1\n", encoding="utf-8")
    try:
        payload = {"tool_name": "Write", "tool_input": {"file_path": str(target)}}
        result = _run_hook("auto_format.py", payload)
        assert result.returncode == 0, result.stderr
        assert target.read_text(encoding="utf-8") == "x = 1\n"
    finally:
        target.unlink()
