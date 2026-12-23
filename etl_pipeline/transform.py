"""Transform stage: clean and type-coerce the extracted orders.

This stage never drops rows. Anything it cannot coerce becomes NaN/NaT
and is judged by the data-quality stage, which quarantines bad rows
with a reason instead of silently discarding them.
"""

from __future__ import annotations

import logging

import pandas as pd

logger = logging.getLogger(__name__)

_TEXT_COLUMNS = [
    "order_id",
    "customer_id",
    "customer_name",
    "product",
    "category",
    "region",
    "status",
]


def transform_orders(df: pd.DataFrame) -> pd.DataFrame:
    """Return a cleaned copy of ``df`` with typed columns.

    - Trims whitespace; standardises casing (region/category to Title
      Case, status to lower case). Product names are left as supplied so
      values like "USB-C Hub" are not mangled.
    - Coerces ``quantity`` and ``unit_price`` to numbers (currency symbols
      and thousands separators in prices are stripped first).
    - Coerces ``order_date`` to datetime.
    - Adds ``total_amount = quantity * unit_price`` (rounded to 2dp),
      NaN where either input could not be coerced.
    """
    out = df.copy()

    for col in _TEXT_COLUMNS:
        out[col] = out[col].astype("string").str.strip()
        # Empty strings are missing values, not data.
        out[col] = out[col].replace("", pd.NA)

    for col in ("category", "region"):
        out[col] = out[col].str.title()
    out["status"] = out["status"].str.lower()

    out["quantity"] = pd.to_numeric(out["quantity"], errors="coerce")

    price = (
        out["unit_price"]
        .astype("string")
        .str.strip()
        .str.replace(r"[£$€,\s]", "", regex=True)
    )
    out["unit_price"] = pd.to_numeric(price, errors="coerce")

    out["order_date"] = pd.to_datetime(
        out["order_date"], errors="coerce", format="mixed"
    )

    out["total_amount"] = (out["quantity"] * out["unit_price"]).round(2)

    logger.info("Transformed %d row(s)", len(out))
    return out
