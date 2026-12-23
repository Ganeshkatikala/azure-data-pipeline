"""Data-quality stage: validate transformed rows, quarantine bad ones.

Checks performed per row:
- required fields present (order_id, customer_id, product)
- order_id not a duplicate of an earlier row (first occurrence is kept)
- order_date parsed successfully
- quantity is a positive whole number
- unit_price is a non-negative number
- status is one of the known values

Rows that fail are returned separately with a ``quarantine_reason``
column listing every rule they broke, so nothing is dropped silently.
"""

from __future__ import annotations

import logging
from collections import Counter
from dataclasses import dataclass, field

import pandas as pd

logger = logging.getLogger(__name__)

VALID_STATUSES = {"completed", "pending", "cancelled", "refunded"}


@dataclass
class QualityReport:
    """Summary of one quality-check run."""

    total_rows: int
    valid_rows: int
    quarantined_rows: int
    null_counts: dict[str, int] = field(default_factory=dict)
    duplicate_order_ids: list[str] = field(default_factory=list)
    reason_counts: dict[str, int] = field(default_factory=dict)

    def as_dict(self) -> dict:
        return {
            "total_rows": self.total_rows,
            "valid_rows": self.valid_rows,
            "quarantined_rows": self.quarantined_rows,
            "null_counts": self.null_counts,
            "duplicate_order_ids": self.duplicate_order_ids,
            "reason_counts": self.reason_counts,
        }


def _is_missing(value) -> bool:
    return value is None or (not isinstance(value, str) and pd.isna(value)) or (
        isinstance(value, str) and not value.strip()
    )


def _row_reasons(row: pd.Series, seen_order_ids: set) -> list[str]:
    reasons: list[str] = []

    for col in ("order_id", "customer_id", "product"):
        if _is_missing(row.get(col)):
            reasons.append(f"missing_{col}")

    order_id = row.get("order_id")
    if not _is_missing(order_id):
        if order_id in seen_order_ids:
            reasons.append("duplicate_order_id")
        else:
            seen_order_ids.add(order_id)

    if pd.isna(row.get("order_date")):
        reasons.append("invalid_order_date")

    quantity = row.get("quantity")
    if pd.isna(quantity) or quantity <= 0 or float(quantity) != int(quantity):
        reasons.append("invalid_quantity")

    unit_price = row.get("unit_price")
    if pd.isna(unit_price) or unit_price < 0:
        reasons.append("invalid_unit_price")

    if row.get("status") not in VALID_STATUSES:
        reasons.append("invalid_status")

    return reasons


def split_valid_and_quarantine(
    df: pd.DataFrame,
) -> tuple[pd.DataFrame, pd.DataFrame, QualityReport]:
    """Split transformed ``df`` into (valid, quarantine, report).

    Valid rows have ``quantity`` cast to int and prices to float, ready
    for loading. Quarantined rows keep their transformed values plus a
    ``quarantine_reason`` column.
    """
    null_counts = {
        col: int(df[col].isna().sum()) for col in df.columns if df[col].isna().any()
    }

    seen_order_ids: set = set()
    reasons_per_row: list[list[str]] = []
    duplicate_ids: list[str] = []
    for _, row in df.iterrows():
        reasons = _row_reasons(row, seen_order_ids)
        reasons_per_row.append(reasons)
        if "duplicate_order_id" in reasons:
            duplicate_ids.append(str(row["order_id"]))

    reason_counts = Counter(r for reasons in reasons_per_row for r in reasons)

    valid_mask = pd.Series(
        [not reasons for reasons in reasons_per_row], index=df.index
    )
    valid = df[valid_mask].copy()
    quarantine = df[~valid_mask].copy()
    quarantine["quarantine_reason"] = [
        ";".join(reasons) for reasons, ok in zip(reasons_per_row, valid_mask) if not ok
    ]

    if not valid.empty:
        valid["quantity"] = valid["quantity"].astype(int)
        valid["unit_price"] = valid["unit_price"].astype(float)
        valid["total_amount"] = valid["total_amount"].astype(float)

    report = QualityReport(
        total_rows=len(df),
        valid_rows=len(valid),
        quarantined_rows=len(quarantine),
        null_counts=null_counts,
        duplicate_order_ids=duplicate_ids,
        reason_counts=dict(reason_counts),
    )
    logger.info(
        "Quality check: %d total, %d valid, %d quarantined %s",
        report.total_rows,
        report.valid_rows,
        report.quarantined_rows,
        report.reason_counts or "",
    )
    return valid, quarantine, report
