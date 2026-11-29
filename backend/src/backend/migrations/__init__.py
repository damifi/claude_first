from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import Engine

SCRIPT_LOCATION: Path = Path(__file__).resolve().parent


def run_migrations(engine: Engine) -> None:
    """Upgrade the database to the latest revision (no-op if already there)."""
    config = Config()
    config.set_main_option("script_location", str(SCRIPT_LOCATION))
    with engine.begin() as connection:
        config.attributes["connection"] = connection
        command.upgrade(config, "head")
