import pandas as pd

from etl_pipeline.quality import split_valid_and_quarantine
from etl_pipeline.transform import transform_orders


def _transformed(rows):
    base = {
        "order_id": "ORD-1",
        "order_date": "2026-11-02",
        "customer_id": "CUST-1",
        "customer_name": "Aisha Khan",
        "product": "Wireless Mouse",
        "category": "Electronics",
        "quantity": "2",
        "unit_price": "24.99",
        "region": "London",
        "status": "completed",
    }
    return transform_orders(pd.DataFrame([{**base, **r} for r in rows]))


def test_valid_rows_pass_and_are_typed():
    valid, quarantine, report = split_valid_and_quarantine(_transformed([{}, {"order_id": "ORD-2"}]))
    assert len(valid) == 2
    assert len(quarantine) == 0
    assert report.valid_rows == 2
    assert report.quarantined_rows == 0
    assert str(valid["quantity"].dtype).startswith("int")


def test_duplicate_order_id_quarantined_keeps_first():
    valid, quarantine, report = split_valid_and_quarantine(_transformed([{}, {}]))
    assert len(valid) == 1
    assert len(quarantine) == 1
    assert quarantine.iloc[0]["quarantine_reason"] == "duplicate_order_id"
    assert report.duplicate_order_ids == ["ORD-1"]


def test_nulls_and_invalid_values_reported_with_reasons():
    df = _transformed(
        [
            {},
            {
                "order_id": "ORD-2",
                "customer_id": None,
                "order_date": "not-a-date",
                "quantity": "-3",
                "unit_price": "-1.00",
                "status": "shipped-ish",
            },
        ]
    )
    valid, quarantine, report = split_valid_and_quarantine(df)
    assert len(valid) == 1
    assert len(quarantine) == 1
    reasons = quarantine.iloc[0]["quarantine_reason"].split(";")
    assert "missing_customer_id" in reasons
    assert "invalid_order_date" in reasons
    assert "invalid_quantity" in reasons
    assert "invalid_unit_price" in reasons
    assert "invalid_status" in reasons
    assert report.null_counts.get("customer_id") == 1
    assert report.reason_counts["invalid_quantity"] == 1


def test_fractional_quantity_is_invalid():
    _, quarantine, _ = split_valid_and_quarantine(_transformed([{"quantity": "1.5"}]))
    assert len(quarantine) == 1
    assert "invalid_quantity" in quarantine.iloc[0]["quarantine_reason"]


def test_zero_price_allowed_but_zero_quantity_not():
    valid, quarantine, _ = split_valid_and_quarantine(
        _transformed(
            [
                {"unit_price": "0.00"},
                {"order_id": "ORD-2", "quantity": "0"},
            ]
        )
    )
    assert len(valid) == 1
    assert len(quarantine) == 1
