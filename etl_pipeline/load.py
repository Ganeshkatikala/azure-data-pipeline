"""Load stage: SQLite locally, Azure SQL Database when configured.

The local target uses only the Python standard library (``sqlite3``), so
the pipeline and its tests run with no Azure account and no network.

The Azure SQL target is *ready* but not exercised by the tests: it reads
a SQLAlchemy connection string from the ``AZURE_SQL_CONNECTION_STRING``
environment variable (never hard-coded, never committed) and imports
SQLAlchemy lazily. Using it for real additionally needs the pyodbc
driver plus Microsoft's ODBC Driver for SQL Server — see
``requirements-azure.txt`` and the README's Azure section. As of writing
this project has NOT been deployed to Azure.
"""

from __future__ import annotations

import logging
import os
import re
import sqlite3
from pathlib import Path

import pandas as pd

logger = logging.getLogger(__name__)

AZURE_CONNECTION_ENV_VAR = "AZURE_SQL_CONNECTION_STRING"

# Column order used for both load targets.
LOAD_COLUMNS = [
    "order_id",
    "order_date",
    "customer_id",
    "customer_name",
    "product",
    "category",
    "quantity",
    "unit_price",
    "total_amount",
    "region",
    "status",
]

_TABLE_NAME_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")


def _validate_table_name(table: str) -> str:
    """Table names cannot be bound parameters, so allow-list the shape."""
    if not _TABLE_NAME_RE.match(table):
        raise ValueError(
            f"Invalid table name {table!r}: use letters, digits and "
            "underscores, starting with a letter or underscore."
        )
    return table


def _prepare_for_load(df: pd.DataFrame) -> pd.DataFrame:
    """Select load columns; render dates as ISO strings for storage."""
    out = df.copy()
    out["order_date"] = pd.to_datetime(out["order_date"]).dt.strftime("%Y-%m-%d")
    # pandas "string" dtype / pd.NA -> plain None for DB drivers.
    out = out[LOAD_COLUMNS].astype(object)
    return out.where(pd.notna(out), None)


def load_to_sqlite(
    df: pd.DataFrame,
    db_path: str | Path,
    table: str = "orders",
    if_exists: str = "replace",
) -> int:
    """Load valid rows into a local SQLite database. Returns rows loaded."""
    table = _validate_table_name(table)
    if if_exists not in ("replace", "append"):
        raise ValueError("if_exists must be 'replace' or 'append'")

    db_path = Path(db_path)
    if db_path.parent != Path(""):
        db_path.parent.mkdir(parents=True, exist_ok=True)

    prepared = _prepare_for_load(df)
    placeholders = ", ".join("?" for _ in LOAD_COLUMNS)
    columns = ", ".join(LOAD_COLUMNS)

    with sqlite3.connect(db_path) as conn:
        if if_exists == "replace":
            conn.execute(f"DROP TABLE IF EXISTS {table}")
        conn.execute(
            f"""
            CREATE TABLE IF NOT EXISTS {table} (
                order_id      TEXT PRIMARY KEY,
                order_date    TEXT NOT NULL,
                customer_id   TEXT NOT NULL,
                customer_name TEXT,
                product       TEXT NOT NULL,
                category      TEXT,
                quantity      INTEGER NOT NULL,
                unit_price    REAL NOT NULL,
                total_amount  REAL NOT NULL,
                region        TEXT,
                status        TEXT NOT NULL
            )
            """
        )
        conn.executemany(
            f"INSERT INTO {table} ({columns}) VALUES ({placeholders})",
            prepared.itertuples(index=False, name=None),
        )
        conn.commit()

    logger.info("Loaded %d row(s) into SQLite %s table %s", len(prepared), db_path, table)
    return len(prepared)


def get_azure_connection_string(connection_string: str | None = None) -> str:
    """Return the Azure SQL connection string, or raise with guidance.

    The value comes from the argument if given, otherwise from the
    ``AZURE_SQL_CONNECTION_STRING`` environment variable. It is a secret:
    keep it in the environment / a secret store, never in source control.
    """
    value = connection_string or os.environ.get(AZURE_CONNECTION_ENV_VAR)
    if not value:
        raise ValueError(
            f"No Azure SQL connection string: set the "
            f"{AZURE_CONNECTION_ENV_VAR} environment variable "
            f"(see .env.example). The local SQLite target needs no setup."
        )
    return value


def load_to_azure_sql(
    df: pd.DataFrame,
    table: str = "orders",
    connection_string: str | None = None,
    if_exists: str = "append",
) -> int:
    """Load valid rows into Azure SQL Database via SQLAlchemy + pyodbc.

    Not called by the test suite (it needs a real Azure SQL database).
    Raises ValueError before any network activity if no connection
    string is configured, and RuntimeError if SQLAlchemy is not installed.
    """
    table = _validate_table_name(table)
    conn_str = get_azure_connection_string(connection_string)

    try:
        from sqlalchemy import create_engine
    except ImportError as exc:  # pragma: no cover - depends on environment
        raise RuntimeError(
            "SQLAlchemy is not installed. Install requirements.txt (and "
            "requirements-azure.txt for the pyodbc driver) to use the "
            "Azure SQL target."
        ) from exc

    prepared = _prepare_for_load(df)
    engine = create_engine(conn_str)
    try:
        prepared.to_sql(table, engine, if_exists=if_exists, index=False)
    finally:
        engine.dispose()

    logger.info("Loaded %d row(s) into Azure SQL table %s", len(prepared), table)
    return len(prepared)
