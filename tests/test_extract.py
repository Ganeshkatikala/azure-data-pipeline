import pandas as pd
import pytest

from etl_pipeline.extract import REQUIRED_COLUMNS, ExtractError, extract_csv


def test_extract_reads_rows_and_columns(sample_csv):
    df = extract_csv(sample_csv)
    assert list(df.columns) == REQUIRED_COLUMNS
    assert len(df) == 4
    assert df.loc[0, "order_id"] == "ORD-1"


def test_extract_missing_file_raises(tmp_path):
    with pytest.raises(ExtractError, match="not found"):
        extract_csv(tmp_path / "does-not-exist.csv")


def test_extract_missing_column_raises(tmp_path):
    path = tmp_path / "bad.csv"
    path.write_text("order_id,quantity\nORD-1,2\n", encoding="utf-8")
    with pytest.raises(ExtractError, match="missing required column"):
        extract_csv(path)


def test_extract_empty_file_raises(tmp_path):
    path = tmp_path / "empty.csv"
    path.write_text("", encoding="utf-8")
    with pytest.raises(ExtractError, match="empty"):
        extract_csv(path)


def test_extract_normalises_headers(tmp_path):
    path = tmp_path / "headers.csv"
    header = ",".join(f" {c.upper()} " for c in REQUIRED_COLUMNS)
    row = "ORD-1,2026-11-02,CUST-1,Aisha Khan,Mouse,Electronics,1,9.99,London,completed"
    path.write_text(f"{header}\n{row}\n", encoding="utf-8")
    df = extract_csv(path)
    assert list(df.columns) == REQUIRED_COLUMNS
    assert isinstance(df, pd.DataFrame)
