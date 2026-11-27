from collections.abc import Iterator
from pathlib import Path

import pytest

DEFAULT_URL = "postgresql+psycopg://app:app@127.0.0.1:5432/app"
BACKEND_DIR = Path(__file__).resolve().parent.parent


@pytest.fixture(autouse=True)
def _isolate_env(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    monkeypatch.delenv("DATABASE_URL", raising=False)
    from backend.config import get_settings

    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


def test_default_database_url_when_no_env_and_no_file() -> None:
    from backend.config import Settings

    assert Settings(_env_file=None).database_url == DEFAULT_URL


def test_database_url_from_environment_variable(monkeypatch: pytest.MonkeyPatch) -> None:
    from backend.config import Settings

    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg://u:p@db:5433/x")
    assert Settings(_env_file=None).database_url == "postgresql+psycopg://u:p@db:5433/x"


def test_database_url_from_env_file(tmp_path: Path) -> None:
    from backend.config import Settings

    env_file = tmp_path / ".env"
    env_file.write_text("DATABASE_URL=postgresql+psycopg://f:f@filehost:5432/fdb\n")
    assert Settings(_env_file=env_file).database_url == "postgresql+psycopg://f:f@filehost:5432/fdb"


def test_environment_variable_takes_precedence_over_env_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from backend.config import Settings

    env_file = tmp_path / ".env"
    env_file.write_text("DATABASE_URL=postgresql+psycopg://f:f@filehost:5432/fdb\n")
    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg://e:e@envhost:5432/edb")
    assert Settings(_env_file=env_file).database_url == "postgresql+psycopg://e:e@envhost:5432/edb"


def test_get_settings_returns_cached_instance() -> None:
    from backend.config import get_settings

    assert get_settings() is get_settings()


def test_env_example_documents_default_database_url() -> None:
    lines = (BACKEND_DIR / ".env.example").read_text(encoding="utf-8").splitlines()
    assert f"DATABASE_URL={DEFAULT_URL}" in [line.strip() for line in lines]
    assert any(line.strip().startswith("#") for line in lines)
