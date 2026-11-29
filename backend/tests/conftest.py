import os

import pytest
from sqlalchemy.engine import make_url

from backend.config import get_settings
from backend.db import check_database, create_db_engine


@pytest.hookimpl(trylast=True)
def pytest_collection_modifyitems(config: pytest.Config, items: list[pytest.Item]) -> None:
    integration = [item for item in items if item.get_closest_marker("integration")]
    if not integration:
        return  # nothing to probe
    settings = get_settings()
    engine = create_db_engine(settings)
    try:
        reachable = check_database(engine)
    finally:
        engine.dispose()
    if reachable:
        return
    url = make_url(settings.database_url)
    if os.environ.get("REQUIRE_DB", "") not in ("", "0"):
        # CI sets REQUIRE_DB so a broken DB setup fails loudly instead of skipping silently.
        raise pytest.UsageError(
            f"REQUIRE_DB is set but the database is not reachable at {url.host}:{url.port}"
        )
    skip = pytest.mark.skip(reason=f"database not reachable at {url.host}:{url.port}")
    for item in integration:
        item.add_marker(skip)
