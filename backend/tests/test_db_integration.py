import pytest
from backend.db import check_database, get_engine
from sqlalchemy import text
from sqlalchemy.orm import Session

pytestmark = pytest.mark.integration


def test_check_database_true_against_compose_db() -> None:
    assert check_database(get_engine()) is True


def test_select_1_via_session_returns_1() -> None:
    with Session(get_engine()) as session:
        assert session.execute(text("SELECT 1")).scalar_one() == 1
