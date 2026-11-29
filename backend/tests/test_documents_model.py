from sqlalchemy import Integer, Text, UniqueConstraint
from sqlalchemy.types import DateTime


def test_document_model_maps_documents_table_with_expected_columns() -> None:
    from backend.models import Base, Document

    table = Base.metadata.tables["documents"]

    assert Document.__table__ is table
    assert set(table.columns.keys()) == {
        "id",
        "filename",
        "content_type",
        "size_bytes",
        "content_sha256",
        "content",
        "uploaded_at",
    }
    assert table.c.id.primary_key
    assert isinstance(table.c.id.type, Integer)
    assert isinstance(table.c.size_bytes.type, Integer)
    for name in ("filename", "content_type", "content_sha256", "content"):
        assert isinstance(table.c[name].type, Text), name
    assert isinstance(table.c.uploaded_at.type, DateTime)
    assert table.c.uploaded_at.type.timezone


def test_document_model_columns_are_not_nullable() -> None:
    from backend.models import Base

    table = Base.metadata.tables["documents"]

    for column in table.columns:
        assert not column.nullable, column.name


def test_document_model_declares_unique_content_sha256() -> None:
    from backend.models import Base

    table = Base.metadata.tables["documents"]
    unique_cols = {
        tuple(c.name for c in constraint.columns)
        for constraint in table.constraints
        if isinstance(constraint, UniqueConstraint)
    } | {tuple(c.name for c in index.columns) for index in table.indexes if index.unique}

    assert ("content_sha256",) in unique_cols or table.c.content_sha256.unique
