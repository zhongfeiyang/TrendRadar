"""Run database integration tests in a fresh, disposable PostgreSQL schema."""

import os
import uuid
from pathlib import Path
import pytest
import psycopg
from psycopg import sql


@pytest.fixture
def postgres_schema(monkeypatch):
    url = os.getenv("TEST_DATABASE_URL")
    if not url:
        pytest.skip("Set TEST_DATABASE_URL to run PostgreSQL integration tests")
    schema = "trendradar_test_" + uuid.uuid4().hex
    ddl = (Path(__file__).parents[1] / "docs/postgresql-schema.sql").read_text(
        encoding="utf8"
    )
    ddl = ddl.replace(
        "CREATE SCHEMA IF NOT EXISTS radar;", f"CREATE SCHEMA {schema};"
    ).replace("TO radar, pg_catalog", f"TO {schema}, pg_catalog")
    with psycopg.connect(url, autocommit=True) as conn:
        conn.execute(ddl)
        monkeypatch.setenv("DATABASE_URL", url)
        monkeypatch.setenv("DATABASE_SCHEMA", schema)
        try:
            yield
        finally:
            conn.execute(
                sql.SQL("DROP SCHEMA {} CASCADE").format(sql.Identifier(schema))
            )
