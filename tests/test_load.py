import sqlite3

import pandas as pd
import pytest

from etl_pipeline.load import (
    get_azure_connection_string,
    load_to_azure_sql,
    load_to_sqlite,
)
from etl_pipeline.quality import split_valid_and_quarantine
from etl_pipeline.transform import transform_orders


@pytest.fixture
def valid_orders(raw_orders):
    valid, quarantine, _ = split_valid_and_quarantine(transform_orders(raw_orders))
    assert len(quarantine) == 0
    return valid


def test_load_to_sqlite_creates_table_and_rows(valid_orders, tmp_path):
    db = tmp_path / "nested" / "orders.db"
    loaded = load_to_sqlite(valid_orders, db)
    assert loaded == 2

    with sqlite3.connect(db) as conn:
        rows = conn.execute(
            "SELECT order_id, order_date, quantity, total_amount "
            "FROM orders ORDER BY order_id"
        ).fetchall()
    assert rows == [
        ("ORD-1", "2026-11-02", 2, 49.98),
        ("ORD-2", "2026-11-03", 1, 19.99),
    ]


def test_load_to_sqlite_replace_is_idempotent(valid_orders, tmp_path):
    db = tmp_path / "orders.db"
    load_to_sqlite(valid_orders, db)
    load_to_sqlite(valid_orders, db)  # replace, not duplicate
    with sqlite3.connect(db) as conn:
        count = conn.execute("SELECT COUNT(*) FROM orders").fetchone()[0]
    assert count == 2


def test_load_rejects_unsafe_table_name(valid_orders, tmp_path):
    with pytest.raises(ValueError, match="Invalid table name"):
        load_to_sqlite(valid_orders, tmp_path / "x.db", table="orders; DROP TABLE orders")


def test_load_rejects_bad_if_exists(valid_orders, tmp_path):
    with pytest.raises(ValueError, match="if_exists"):
        load_to_sqlite(valid_orders, tmp_path / "x.db", if_exists="overwrite")


def test_azure_connection_string_from_env(monkeypatch):
    monkeypatch.setenv("AZURE_SQL_CONNECTION_STRING", "mssql+pyodbc://example")
    assert get_azure_connection_string() == "mssql+pyodbc://example"
    # Explicit argument wins over the environment.
    assert get_azure_connection_string("explicit") == "explicit"


def test_azure_load_without_connection_string_fails_before_network(
    valid_orders, monkeypatch
):
    monkeypatch.delenv("AZURE_SQL_CONNECTION_STRING", raising=False)
    with pytest.raises(ValueError, match="AZURE_SQL_CONNECTION_STRING"):
        load_to_azure_sql(valid_orders)


def test_azure_load_validates_table_name_first(valid_orders, monkeypatch):
    monkeypatch.delenv("AZURE_SQL_CONNECTION_STRING", raising=False)
    with pytest.raises(ValueError, match="Invalid table name"):
        load_to_azure_sql(valid_orders, table="bad-name!")
