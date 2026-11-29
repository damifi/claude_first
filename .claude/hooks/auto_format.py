"""PostToolUse hook for Edit/Write: format the touched file.

Python files -> `ruff format` (backend config); frontend files -> `prettier --write`.
Never blocks: a formatter failure (e.g. a syntax error) is left for lint to report.
"""

import contextlib
import os
import subprocess
from pathlib import Path

from hooklib import read_input

PRETTIER_EXTENSIONS: frozenset[str] = frozenset(
    {".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs", ".css", ".json", ".md", ".html"}
)


def formatter_command(file_path: str, project_dir: Path) -> tuple[list[str], Path] | None:
    """Return (argv, cwd) to format `file_path`, or None if it is not ours to format."""
    path = Path(file_path)
    if not path.is_absolute():
        path = project_dir / path
    try:
        relative = path.resolve().relative_to(project_dir.resolve())
    except ValueError:
        return None
    backend = project_dir / "backend"
    frontend = project_dir / "frontend"
    if path.suffix == ".py":
        config = str(backend / "pyproject.toml")
        return ["uv", "run", "--quiet", "ruff", "format", "--config", config, str(path)], backend
    top = relative.parts[0] if relative.parts else ""
    skipped = {"node_modules", "dist"}
    if (
        top == "frontend"
        and path.suffix in PRETTIER_EXTENSIONS
        and not skipped & set(relative.parts)
    ):
        prettier = str(frontend / "node_modules" / "prettier" / "bin" / "prettier.cjs")
        return ["node", prettier, "--write", "--log-level", "warn", str(path)], frontend
    return None


def main() -> None:
    data = read_input()
    file_path = data.get("tool_input", {}).get("file_path", "")
    project_dir = Path(os.environ.get("CLAUDE_PROJECT_DIR") or data.get("cwd") or ".")
    command = formatter_command(file_path, project_dir) if file_path else None
    if command is None:
        return
    argv, cwd = command
    with contextlib.suppress(OSError, subprocess.TimeoutExpired):
        subprocess.run(argv, cwd=cwd, capture_output=True, timeout=60)


if __name__ == "__main__":
    main()
