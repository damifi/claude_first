"""PreToolUse hook for Bash: block destructive git/gh commands, in any form.

Blocks reset, merge, rebase, non-fast-forward pulls, stash (except list/show), force branch
moves/deletes, `clean -f`, `gh pr merge` (except arming auto-merge for a low-risk task, see
merge_policy.py), and every push that could change `main` or rewrite
history. Commands are tokenized (quotes, `&&`, `;`, `|`, subshells) and nested shells such as
`bash -c "..."` are checked recursively. Best effort, not a sandbox.
"""

import shlex
from collections.abc import Callable
from pathlib import Path
from typing import Any

from hooklib import current_branch, run_guard
from merge_policy import check_merge

PROTECTED_BRANCHES: frozenset[str] = frozenset({"main", "master"})
OPERATORS: frozenset[str] = frozenset({";", "&", "&&", "|", "||", "(", ")", "\n"})
WRAPPERS: frozenset[str] = frozenset({"sudo", "env", "command", "exec", "time", "nohup", "xargs"})
# git global options that take a separate value: `git -C path status`.
GIT_OPTS_WITH_VALUE: frozenset[str] = frozenset(
    {"-C", "-c", "--git-dir", "--work-tree", "--namespace", "--config-env", "--super-prefix"}
)
PUSH_FORCE_FLAGS: tuple[str, ...] = (
    "-f",
    "--force",
    "--force-with-lease",
    "--force-if-includes",
    "--mirror",
    "--all",
    "--delete",
    "-d",
    "--prune",
)

BranchResolver = Callable[[Path], str | None]


def check_command(
    command: str, cwd: Path, branch_of: BranchResolver = current_branch
) -> str | None:
    """Return a block reason for a shell command line, or None if it is allowed."""
    try:
        lexer = shlex.shlex(command, posix=True, punctuation_chars=";&|()\n")
        lexer.whitespace_split = True
        tokens = list(lexer)
    except ValueError:
        # Unparseable (e.g. unbalanced quotes): be conservative only if git/gh is involved.
        if "git" in command or "gh " in command:
            return "Could not parse this command safely; rewrite it without odd quoting."
        return None

    for simple in _split(tokens):
        reason = _check_simple(simple, cwd, branch_of)
        if reason:
            return reason
    return None


def _split(tokens: list[str]) -> list[list[str]]:
    commands: list[list[str]] = [[]]
    for token in tokens:
        if token in OPERATORS or set(token) <= set(";&|()\n"):
            commands.append([])
        else:
            commands[-1].append(token)
    return [c for c in commands if c]


def _check_simple(args: list[str], cwd: Path, branch_of: BranchResolver) -> str | None:
    # Nested command strings (`bash -c "git reset"`, `eval "..."`, PowerShell -Command ...).
    for arg in args[1:]:
        if any(ch.isspace() for ch in arg) and ("git" in arg or "gh" in arg):
            reason = check_command(arg, cwd, branch_of)
            if reason:
                return reason

    # Skip env assignments (FOO=bar) and wrappers (sudo, env, ...).
    i = 0
    while i < len(args) and (
        "=" in args[i] and not args[i].startswith("-") or _name(args[i]) in WRAPPERS
    ):
        i += 1
    args = args[i:]
    if not args:
        return None
    program = _name(args[0])
    if program == "git":
        return _check_git(args[1:], cwd, branch_of)
    if program == "gh" and args[1:3] == ["pr", "merge"]:
        return check_merge(args[3:], cwd)
    if program in {"eval"}:
        return check_command(" ".join(args[1:]), cwd, branch_of)
    return None


def _name(token: str) -> str:
    name = token.replace("\\", "/").rsplit("/", 1)[-1].lower()
    return name.removesuffix(".exe")


def _check_git(args: list[str], cwd: Path, branch_of: BranchResolver) -> str | None:
    # Consume global options, honoring -C <path> for the branch lookup.
    i = 0
    while i < len(args) and args[i].startswith("-"):
        if args[i] == "-C" and i + 1 < len(args):
            cwd = cwd / args[i + 1]
        if args[i] in GIT_OPTS_WITH_VALUE:
            i += 1
        i += 1
    if i >= len(args):
        return None
    sub, rest = args[i], args[i + 1 :]

    if sub in {"reset", "merge", "rebase"}:
        hint = " Use `git restore --staged <file>` to unstage." if sub == "reset" else ""
        return f"`git {sub}` is blocked by the git-safety hook.{hint}"
    if sub == "pull" and "--ff-only" not in rest:
        return "Only `git pull --ff-only` is allowed (a plain pull may merge or rebase)."
    if sub == "stash" and (not rest or rest[0] not in {"list", "show"}):
        return "`git stash` is blocked: it can hide another session's work. Commit instead."
    if sub == "branch" and any(a in {"-D", "-f", "--force", "-M", "-C"} for a in rest):
        return "Force-deleting/moving branches is blocked. `git branch -d` (safe delete) is fine."
    if sub == "checkout" and any(a in {"-B", "-f", "--force"} for a in rest):
        return "`git checkout -B/-f` is blocked: it can discard work."
    if sub == "switch" and any(
        a in {"-C", "--force-create", "-f", "--force", "--discard-changes"} for a in rest
    ):
        return "`git switch -C/-f` is blocked: it can discard work."
    if sub == "clean" and any(_has_short_flag(a, "f") or a == "--force" for a in rest):
        return "`git clean -f` is blocked: it deletes untracked files."
    if sub == "push":
        return _check_push(rest, cwd, branch_of)
    return None


def _has_short_flag(arg: str, flag: str) -> bool:
    return arg.startswith("-") and not arg.startswith("--") and flag in arg[1:]


def _check_push(rest: list[str], cwd: Path, branch_of: BranchResolver) -> str | None:
    for arg in rest:
        if any(arg == f or arg.startswith(f + "=") for f in PUSH_FORCE_FLAGS) or (
            _has_short_flag(arg, "f") or _has_short_flag(arg, "d")
        ):
            return f"`git push {arg}` is blocked: no force-push, delete, mirror or --all pushes."
    positional = [a for a in rest if not a.startswith("-")]
    refspecs = positional[1:]  # first positional is the remote
    if not refspecs:
        branch = branch_of(cwd)
        if branch is None or branch in PROTECTED_BRANCHES:
            return (
                f"Bare `git push` on branch {branch or '(unknown)'} is blocked. "
                "Push a task branch explicitly: `git push -u origin task/<id>-<slug>`."
            )
        return None
    for spec in refspecs:
        if spec.startswith("+"):
            return f"Force refspec `{spec}` is blocked."
        src, _, dst = spec.partition(":")
        if spec.startswith(":"):
            return f"Deleting a remote branch (`{spec}`) is blocked."
        target = (dst or src).removeprefix("refs/heads/")
        if target in PROTECTED_BRANCHES or (
            src == "HEAD" and not dst and branch_of(cwd) in PROTECTED_BRANCHES
        ):
            return f"Pushing to `{target}` is blocked: changes reach main only via a merged PR."
    return None


def guard(data: dict[str, Any]) -> str | None:
    command = data.get("tool_input", {}).get("command", "")
    return check_command(command, Path(data.get("cwd") or "."))


def main() -> None:
    run_guard("git-safety", guard)


if __name__ == "__main__":
    main()
