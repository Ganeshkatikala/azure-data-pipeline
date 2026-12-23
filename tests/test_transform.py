import pandas as pd

from etl_pipeline.transform import transform_orders


def test_transform_coerces_types_and_total(raw_orders):
    out = transform_orders(raw_orders)
    assert out.loc[0, "quantity"] == 2
    assert out.loc[0, "unit_price"] == 24.99  # £ stripped
    assert out.loc[0, "total_amount"] == 49.98
    assert out.loc[0, "order_date"] == pd.Timestamp("2026-11-02")


def test_transform_standardises_text(raw_orders):
    out = transform_orders(raw_orders)
    assert out.loc[0, "customer_name"] == "Aisha Khan"  # trimmed
    assert out.loc[0, "category"] == "Electronics"  # title case
    assert out.loc[0, "region"] == "London"
    assert out.loc[0, "status"] == "completed"  # lower case


def test_transform_bad_values_become_null_not_crash(raw_orders):
    raw_orders.loc[0, "quantity"] = "two"
    raw_orders.loc[0, "unit_price"] = "free!"
    raw_orders.loc[0, "order_date"] = "not-a-date"
    out = transform_orders(raw_orders)
    assert pd.isna(out.loc[0, "quantity"])
    assert pd.isna(out.loc[0, "unit_price"])
    assert pd.isna(out.loc[0, "order_date"])
    assert pd.isna(out.loc[0, "total_amount"])
    assert len(out) == 2  # rows are never dropped here


def test_transform_does_not_mutate_input(raw_orders):
    before = raw_orders.copy(deep=True)
    transform_orders(raw_orders)
    pd.testing.assert_frame_equal(raw_orders, before)
