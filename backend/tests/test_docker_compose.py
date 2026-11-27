"""Tests for T-001: docker-compose.yml with PostgreSQL + pgvector."""

import shutil
import subprocess
from pathlib import Path
from typing import Any

import pytest
import yaml

REPO_ROOT = Path(__file__).resolve().parents[2]
COMPOSE_FILE = REPO_ROOT / "docker-compose.yml"


@pytest.fixture(scope="module")
def compose() -> dict[str, Any]:
    assert COMPOSE_FILE.is_file(), f"missing {COMPOSE_FILE}"
    data = yaml.safe_load(COMPOSE_FILE.read_text(encoding="utf-8"))
    assert isinstance(data, dict)
    return data


@pytest.fixture(scope="module")
def db(compose: dict[str, Any]) -> dict[str, Any]:
    return compose["services"]["db"]


def test_exactly_one_service_named_db(compose: dict[str, Any]) -> None:
    assert list(compose["services"].keys()) == ["db"]


def test_no_obsolete_version_key(compose: dict[str, Any]) -> None:
    assert "version" not in compose


def test_db_uses_pgvector_image(db: dict[str, Any]) -> None:
    assert db["image"] == "pgvector/pgvector:pg17"


def test_db_mounts_named_volume_at_data_dir(compose: dict[str, Any], db: dict[str, Any]) -> None:
    mounts = [
        v for v in db["volumes"] if isinstance(v, str) and v.endswith(":/var/lib/postgresql/data")
    ]
    assert len(mounts) == 1
    volume_name = mounts[0].split(":")[0]
    assert not volume_name.startswith((".", "/")), "must be a named volume, not a bind mount"
    assert volume_name in (compose.get("volumes") or {})


def test_db_healthcheck_uses_pg_isready(db: dict[str, Any]) -> None:
    test = db["healthcheck"]["test"]
    text = test if isinstance(test, str) else " ".join(test)
    assert "pg_isready" in text


def test_host_port_is_overridable_with_default_5432(db: dict[str, Any]) -> None:
    ports = [str(p) for p in db["ports"]]
    assert ports == ["${POSTGRES_PORT:-5432}:5432"]


@pytest.mark.parametrize(
    ("var", "default"),
    [("POSTGRES_USER", "app"), ("POSTGRES_PASSWORD", "app"), ("POSTGRES_DB", "app")],
)
def test_credentials_overridable_with_defaults(db: dict[str, Any], var: str, default: str) -> None:
    env = db["environment"]
    if isinstance(env, list):
        env = dict(item.split("=", 1) for item in env)
    assert env[var] == f"${{{var}:-{default}}}"


@pytest.mark.skipif(shutil.which("docker") is None, reason="docker not available")
def test_docker_compose_config_succeeds_without_env_file() -> None:
    result = subprocess.run(
        ["docker", "compose", "config", "--format", "json"],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    if (
        "docker daemon" in result.stderr.lower()
        and result.returncode != 0
        and not COMPOSE_FILE.exists()
    ):
        pass
    assert result.returncode == 0, result.stderr
    import json

    cfg = json.loads(result.stdout)
    assert list(cfg["services"].keys()) == ["db"]
    assert cfg["services"]["db"]["image"] == "pgvector/pgvector:pg17"


def test_claude_md_documents_db_commands() -> None:
    text = (REPO_ROOT / "CLAUDE.md").read_text(encoding="utf-8")
    assert "docker compose up -d" in text
    assert "docker compose down" in text
    assert "docker compose down -v" in text
