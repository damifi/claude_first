import os
import subprocess
import sys
from pathlib import Path

BACKEND_DIR: Path = Path(__file__).resolve().parent.parent
# Nothing listens on port 1, so the DB probe fails fast.
UNREACHABLE_URL: str = "postgresql+psycopg://app:app@127.0.0.1:1/app"


def _run_integration_tests(require_db: str | None) -> subprocess.CompletedProcess[str]:
    env = {**os.environ, "DATABASE_URL": UNREACHABLE_URL}
    env.pop("REQUIRE_DB", None)
    if require_db is not None:
        env["REQUIRE_DB"] = require_db
    return subprocess.run(
        [sys.executable, "-m", "pytest", "-p", "no:cacheprovider", "tests/test_db_integration.py"],
        cwd=BACKEND_DIR,
        env=env,
        capture_output=True,
        text=True,
        timeout=60,
    )


def test_unreachable_db_skips_integration_tests_by_default() -> None:
    result = _run_integration_tests(require_db=None)
    assert result.returncode == 0, result.stdout + result.stderr
    assert "skipped" in result.stdout


def test_unreachable_db_fails_run_when_require_db_is_set() -> None:
    result = _run_integration_tests(require_db="1")
    assert result.returncode != 0
    output = result.stdout + result.stderr
    assert "REQUIRE_DB" in output
    assert "127.0.0.1:1" in output


def test_require_db_zero_keeps_skip_behavior() -> None:
    result = _run_integration_tests(require_db="0")
    assert result.returncode == 0, result.stdout + result.stderr
    assert "skipped" in result.stdout
