"""PreToolUse hook for Edit/Write/NotebookEdit: on a `task/*` branch the main session
(the /next-task orchestrator) may only edit files under `tasks/`.

Code changes on task branches belong to the test-writer and implementer subagents.
Subagent calls carry `agent_id` and are always allowed. Files outside the project
(memory, scratchpad) are not restricted. Edits via Bash (sed, heredocs) are not covered.
"""

import os
from pathlib import Path
from typing import Any

from hooklib import current_branch, run_guard


def check_edit(
    file_path: str, project_dir: Path, branch: str | None, agent_id: str | None
) -> str | None:
    """Return a block reason, or None if the edit is allowed."""
    if agent_id or not branch or not branch.startswith("task/"):
        return None
    path = Path(file_path)
    if not path.is_absolute():
        path = project_dir / path
    try:
        relative = path.resolve().relative_to(project_dir.resolve())
    except ValueError:
        return None  # outside the project
    if relative.parts and relative.parts[0] == "tasks":
        return None
    return (
        f"On task branch {branch} the main session only orchestrates and may edit only "
        f"tasks/ (tried {relative.as_posix()}). Delegate code and test changes to the "
        "test-writer or implementer subagent."
    )


def guard(data: dict[str, Any]) -> str | None:
    tool_input = data.get("tool_input", {})
    file_path = tool_input.get("file_path") or tool_input.get("notebook_path") or ""
    project_dir = Path(os.environ.get("CLAUDE_PROJECT_DIR") or data.get("cwd") or ".")
    return check_edit(file_path, project_dir, current_branch(project_dir), data.get("agent_id"))


def main() -> None:
    run_guard("edit-guard", guard)


if __name__ == "__main__":
    main()
