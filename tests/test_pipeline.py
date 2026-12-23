import sqlite3
from pathlib import Path

import pandas as pd
import pytest

from etl_pipeline.cli import main
from etl_pipeline.pipeline import run_pipeline

REPO_ROOT = Path(__file__).resolve().parents[1]


def test_run_pipeline_end_to_end(sample_csv, tmp_path):
    db = tmp_path / "orders.db"
    quarantine = tmp_path / "quarantine.csv"
    summary = run_pipeline(sample_csv, db_path=db, quarantine_path=quarantine)

    assert summary["total_rows"] == 4
    assert summary["valid_rows"] == 2
    assert summary["quarantined_rows"] == 2
    assert summary["loaded_rows"] == 2
    assert summary["duplicate_order_ids"] == ["ORD-2"]

    with sqlite3.connect(db) as conn:
        ids = [r[0] for r in conn.execute("SELECT order_id FROM orders ORDER BY order_id")]
    assert ids == ["ORD-1", "ORD-2"]

    quarantined = pd.read_csv(quarantine)
    assert len(quarantined) == 2
    assert set(quarantined["order_id"]) == {"ORD-2", "ORD-3"}
    assert quarantined["quarantine_reason"].str.contains("duplicate_order_id").any()


def test_run_pipeline_rejects_unknown_target(sample_csv, tmp_path):
    with pytest.raises(ValueError, match="target"):
        run_pipeline(sample_csv, db_path=tmp_path / "x.db", target="snowflake")


def test_bundled_sample_data_runs(tmp_path):
    """The shipped sample CSV: 18 rows in, 15 loaded, 3 quarantined."""
    summary = run_pipeline(
        REPO_ROOT / "data" / "sample_orders.csv",
        db_path=tmp_path / "orders.db",
        quarantine_path=tmp_path / "quarantine.csv",
    )
    assert summary["total_rows"] == 18
    assert summary["loaded_rows"] == 15
    assert summary["quarantined_rows"] == 3
    assert summary["reason_counts"] == {
        "duplicate_order_id": 1,
        "invalid_quantity": 1,
        "missing_customer_id": 1,
        "invalid_order_date": 1,
    }


def test_cli_success(sample_csv, tmp_path, capsys):
    exit_code = main(
        [
            "--input", str(sample_csv),
            "--db", str(tmp_path / "orders.db"),
            "--quarantine", str(tmp_path / "quarantine.csv"),
        ]
    )
    assert exit_code == 0
    assert "2 loaded" in capsys.readouterr().out


def test_cli_missing_input_returns_error(tmp_path, capsys):
    exit_code = main(["--input", str(tmp_path / "nope.csv")])
    assert exit_code == 1
    assert "not found" in capsys.readouterr().err
