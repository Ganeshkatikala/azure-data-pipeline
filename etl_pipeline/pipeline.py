"""Pipeline orchestration: extract -> transform -> quality -> load."""

from __future__ import annotations

import logging
from pathlib import Path

from .extract import extract_csv
from .load import load_to_azure_sql, load_to_sqlite
from .quality import split_valid_and_quarantine
from .transform import transform_orders

logger = logging.getLogger(__name__)


def run_pipeline(
    input_path: str | Path,
    db_path: str | Path = "output/orders.db",
    table: str = "orders",
    quarantine_path: str | Path | None = "output/quarantine.csv",
    target: str = "sqlite",
) -> dict:
    """Run the full pipeline and return a summary dict.

    Args:
        input_path: source CSV file.
        db_path: SQLite file (local target only).
        table: destination table name.
        quarantine_path: where to write rejected rows as CSV, or None
            to skip writing the file (rows are still counted/reported).
        target: "sqlite" (default, local) or "azure-sql" (needs the
            AZURE_SQL_CONNECTION_STRING environment variable).
    """
    if target not in ("sqlite", "azure-sql"):
        raise ValueError("target must be 'sqlite' or 'azure-sql'")

    logger.info("Pipeline started: input=%s target=%s table=%s", input_path, target, table)

    raw = extract_csv(input_path)
    transformed = transform_orders(raw)
    valid, quarantine, report = split_valid_and_quarantine(transformed)

    if quarantine_path is not None:
        quarantine_path = Path(quarantine_path)
        if quarantine_path.parent != Path(""):
            quarantine_path.parent.mkdir(parents=True, exist_ok=True)
        # Written even when empty (header only) so the artefact always exists.
        quarantine.to_csv(quarantine_path, index=False)
        logger.info(
            "Wrote %d quarantined row(s) to %s", len(quarantine), quarantine_path
        )

    if target == "sqlite":
        loaded = load_to_sqlite(valid, db_path, table=table)
        destination = f"sqlite:{db_path}#{table}"
    else:
        loaded = load_to_azure_sql(valid, table=table)
        destination = f"azure-sql:#{table}"

    summary = {
        **report.as_dict(),
        "loaded_rows": loaded,
        "target": target,
        "destination": destination,
        "quarantine_path": str(quarantine_path) if quarantine_path else None,
    }
    logger.info("Pipeline finished: %s", summary)
    return summary
