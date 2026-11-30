"""PreToolUse hook for Bash: block destructive git/gh commands, in any form.

Blocks reset, merge, rebase, non-fast-forward pulls, stash (except list/show), force branch
moves/deletes, `clean -f`, `gh pr merge` (except arming auto-merge for a low-risk task, see
merge_policy.py), every push that could change `main` or rewrite history, and pushes to a task
branch whose PR has auto-merge armed. Commands are tokenized (quotes, `&&`, `;`, `|`,
subshells) and nested shells such as `bash -c "..."` are checked recursively. Best effort, not
a sandbox.

Checks that need GitHub/git lookups (arming auto-merge, pushing a task branch) run only after
every syntax check of the whole command line has passed, and at most one per command line, so
the hook stays within its timeout (a timed-out hook might not block).
"""

import shlex
from collections.abc import Callable
from pathlib import Path
from typing import Any

import merge_policy
from hooklib import current_branch, run_guard

PROTECTED_BRANCHES: frozenset[str] = frozenset({"main", "master"})
OPERATORS: frozenset[str] = frozenset({";", "&", "&&", "|", "||", "(", ")", "\n"})
WRAPPERS: frozenset[str] = frozenset({"sudo", "env", "command", "exec", "time", "nohup", "xargs"})
# git global options that take a separate value: `git -C path status`.
GIT_OPTS_WITH_VALUE: frozenset[str] = frozenset(
    {"-C", "-c", "--git-dir", "--work-tree", "--namespace", "--config-env", "--super-prefix"}
)
# gh flags that take a separate value and may sit between `pr` and `merge`: `gh pr -R o/r merge`.
GH_OPTS_WITH_VALUE: frozenset[str] = frozenset({"-R", "--repo", "--hostname"})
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
# A deferred network check, keyed so the same check reached twice (`eval "..."` is seen both
# as a nested string and as a command) counts once.
Lookup = tuple[tuple[str, str], Callable[[], str | None]]
# Env vars that point gh at another repo/host than the one the policy checks.
GH_REDIRECT_VARS: tuple[str, ...] = ("GH_REPO=", "GH_HOST=")


def check_command(
    command: str,
    cwd: Path,
    branch_of: BranchResolver = current_branch,
    armed_of: merge_policy.ArmedLoader | None = None,
) -> str | None:
    """Return a block reason for a shell command line, or None if it is allowed."""
    lookups: list[Lookup] = []
    reason = _check_line(command, cwd, branch_of, armed_of, lookups)
    if reason:
        return reason
    unique = dict(lookups)
    if len(unique) > 1:
        return (
            "Only one `gh pr merge` or task-branch push per command line: run them as "
            "separate commands."
        )
    return next(iter(unique.values()))() if unique else None


def _check_line(
    command: str,
    cwd: Path,
    branch_of: BranchResolver,
    armed_of: merge_policy.ArmedLoader | None,
    lookups: list[Lookup],
) -> str | None:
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
        reason = _check_simple(simple, cwd, branch_of, armed_of, lookups)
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


def _check_simple(
    args: list[str],
    cwd: Path,
    branch_of: BranchResolver,
    armed_of: merge_policy.ArmedLoader | None,
    lookups: list[Lookup],
) -> str | None:
    # Nested command strings (`bash -c "git reset"`, `eval "..."`, PowerShell -Command ...).
    for arg in args[1:]:
        if any(ch.isspace() for ch in arg) and ("git" in arg or "gh" in arg):
            reason = _check_line(arg, cwd, branch_of, armed_of, lookups)
            if reason:
                return reason

    if any(a.startswith(GH_REDIRECT_VARS) for a in args):
        return "Setting `GH_REPO`/`GH_HOST` is blocked: gh must act on this repository."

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
        return _check_git(args[1:], cwd, branch_of, armed_of, lookups)
    if program == "gh":
        return _check_gh(args[1:], cwd, lookups)
    if program in {"eval"}:
        return _check_line(" ".join(args[1:]), cwd, branch_of, armed_of, lookups)
    return None


def _name(token: str) -> str:
    name = token.replace("\\", "/").rsplit("/", 1)[-1].lower()
    return name.removesuffix(".exe")


def _check_gh(args: list[str], cwd: Path, lookups: list[Lookup]) -> str | None:
    """Find the subcommand path past any flags (`gh pr -R o/r merge 1`), then apply the
    merge policy to `pr merge`. Everything that isn't the path goes to the policy, so a
    `-R`/`--repo` there is rejected as an unknown flag."""
    path: list[int] = []
    i = 0
    while i < len(args) and len(path) < 2:
        if args[i].startswith("-"):
            if args[i] in GH_OPTS_WITH_VALUE:
                i += 1
        else:
            path.append(i)
        i += 1
    if [args[p] for p in path] != ["pr", "merge"]:
        return None
    rest = [a for j, a in enumerate(args) if j not in path]
    request = merge_policy.parse_merge(rest)
    if isinstance(request, str):
        return request
    if request.arm:
        lookups.append(
            (
                ("merge", f"{request.number}@{request.head_sha}"),
                lambda: merge_policy.check_arming(request.number, cwd, head_sha=request.head_sha),
            )
        )
    return None


def _check_git(
    args: list[str],
    cwd: Path,
    branch_of: BranchResolver,
    armed_of: merge_policy.ArmedLoader | None,
    lookups: list[Lookup],
) -> str | None:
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
        return _check_push(rest, cwd, branch_of, armed_of, lookups)
    return None


def _has_short_flag(arg: str, flag: str) -> bool:
    return arg.startswith("-") and not arg.startswith("--") and flag in arg[1:]


def _check_push(
    rest: list[str],
    cwd: Path,
    branch_of: BranchResolver,
    armed_of: merge_policy.ArmedLoader | None,
    lookups: list[Lookup],
) -> str | None:
    for arg in rest:
        if any(arg == f or arg.startswith(f + "=") for f in PUSH_FORCE_FLAGS) or (
            _has_short_flag(arg, "f") or _has_short_flag(arg, "d")
        ):
            return f"`git push {arg}` is blocked: no force-push, delete, mirror or --all pushes."
    positional = [a for a in rest if not a.startswith("-")]
    refspecs = positional[1:]  # first positional is the remote
    targets: list[str] = []
    if not refspecs:
        branch = branch_of(cwd)
        if branch is None or branch.lower() in PROTECTED_BRANCHES:
            return (
                f"Bare `git push` on branch {branch or '(unknown)'} is blocked. "
                "Push a task branch explicitly: `git push -u origin task/<id>-<slug>`."
            )
        targets.append(branch)
    for spec in refspecs:
        if spec.startswith("+"):
            return f"Force refspec `{spec}` is blocked."
        src, _, dst = spec.partition(":")
        if spec.startswith(":"):
            return f"Deleting a remote branch (`{spec}`) is blocked."
        target = _push_target(dst or src, cwd, branch_of)
        if target is None:
            return (
                f"Push target in `{spec}` is not a plain branch name: push "
                "`origin <branch>` or `origin HEAD:<branch>`."
            )
        if target.lower() in PROTECTED_BRANCHES:
            return f"Pushing to `{target}` is blocked: changes reach main only via a merged PR."
        targets.append(target)
    task_targets = sorted({t for t in targets if t.startswith("task/")})
    if len(task_targets) > 1:
        return "Push one task branch at a time."
    if task_targets:
        branch = task_targets[0]
        lookups.append(
            (("push", branch), lambda: merge_policy.check_push_target(branch, cwd, armed_of))
        )
    return None


def _push_target(name: str, cwd: Path, branch_of: BranchResolver) -> str | None:
    """Resolve a push destination to a branch name the way git would, or None if it isn't a
    plain branch: `HEAD`/`@`/`head` (case-insensitive on Windows) mean the current branch,
    `refs/heads/x` and `heads/x` mean `x`; other `refs/...`, `@{...}` or `~^:` forms are
    rejected rather than guessed."""
    if name.lower() in {"head", "@"}:
        return branch_of(cwd)
    for prefix in ("refs/heads/", "heads/"):
        if name.startswith(prefix):
            name = name[len(prefix) :]
            break
    if not name or name.startswith("refs/") or any(c in name for c in "@~^:?*[\\ "):
        return None
    if name.lower() in {"head", "heads", "refs"}:
        return None
    return name


def guard(data: dict[str, Any]) -> str | None:
    command = data.get("tool_input", {}).get("command", "")
    return check_command(command, Path(data.get("cwd") or "."))


def main() -> None:
    run_guard("git-safety", guard)


if __name__ == "__main__":
    main()
