"""PostgreSQL connection configuration for TrendRadar."""

import os
from contextlib import contextmanager
from pathlib import Path

import psycopg
from dotenv import dotenv_values
from psycopg import sql


@contextmanager
def postgres_connection():
    """Open a transaction scoped to the configured schema.

    DATABASE_URL must be supplied by the runtime; credentials are never stored
    in the repository. Exceptions roll the transaction back before closing.
    """
    local = dotenv_values(
        Path(__file__).resolve().parents[2] / ".env.local", interpolate=False
    )
    dsn = os.environ.get("DATABASE_URL") or local.get("DATABASE_URL")
    if not dsn:
        raise RuntimeError("DATABASE_URL must be configured for PostgreSQL")
    schema = (
        os.environ.get("DATABASE_SCHEMA") or local.get("DATABASE_SCHEMA") or "radar"
    )
    if not schema or "\x00" in schema:
        raise ValueError("DATABASE_SCHEMA must be a valid PostgreSQL identifier")
    with psycopg.connect(dsn) as conn:
        conn.execute(
            sql.SQL("SET LOCAL search_path TO {}, pg_catalog").format(
                sql.Identifier(schema)
            )
        )
        yield conn
