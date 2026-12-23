"""Extract stage: read a sales/orders CSV file into a DataFrame.

Values are read as strings (with real nulls preserved) so that the
transform stage owns all type coercion, and bad values can be reported
by the data-quality stage instead of crashing the read.
"""

from __future__ import annotations

import logging
from pathlib import Path

import pandas as pd

logger = logging.getLogger(__name__)

REQUIRED_COLUMNS = [
    "order_id",
    "order_date",
    "customer_id",
    "customer_name",
    "product",
    "category",
    "quantity",
    "unit_price",
    "region",
    "status",
]


class ExtractError(Exception):
    """Raised when the source file cannot be read as expected."""


def extract_csv(path: str | Path) -> pd.DataFrame:
    """Read ``path`` as CSV and validate that required columns exist.

    Raises:
        ExtractError: if the file is missing, empty, unparseable, or is
            missing one or more required columns.
    """
    path = Path(path)
    if not path.is_file():
        raise ExtractError(f"Input file not found: {path}")

    try:
        # dtype=str keeps coercion in one place (transform); keep_default_na
        # leaves empty cells as NaN so null checks can see them.
        df = pd.read_csv(path, dtype=str, keep_default_na=True)
    except pd.errors.EmptyDataError as exc:
        raise ExtractError(f"Input file is empty: {path}") from exc
    except (pd.errors.ParserError, UnicodeDecodeError) as exc:
        raise ExtractError(f"Could not parse CSV {path}: {exc}") from exc

    # Normalise header names so " Order_ID " still matches.
    df.columns = [str(c).strip().lower() for c in df.columns]

    missing = [c for c in REQUIRED_COLUMNS if c not in df.columns]
    if missing:
        raise ExtractError(
            f"Input file {path} is missing required column(s): "
            + ", ".join(missing)
        )

    # Keep only the known columns, in a stable order.
    df = df[REQUIRED_COLUMNS]
    logger.info("Extracted %d row(s) from %s", len(df), path)
    return df
