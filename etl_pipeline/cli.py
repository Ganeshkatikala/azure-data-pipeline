"""Command-line entry point.

Examples:
    python -m etl_pipeline --input data/sample_orders.csv
    python -m etl_pipeline --input data/sample_orders.csv --db output/orders.db
    AZURE_SQL_CONNECTION_STRING=... python -m etl_pipeline --target azure-sql
"""

from __future__ import annotations

import argparse
import logging
import sys

from .extract import ExtractError
from .pipeline import run_pipeline


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="etl_pipeline",
        description=(
            "ETL pipeline: extract orders CSV, clean and validate it, "
            "quarantine bad rows, load valid rows to SQLite (default) "
            "or Azure SQL Database (--target azure-sql)."
        ),
    )
    parser.add_argument(
        "--input",
        default="data/sample_orders.csv",
        help="input CSV path (default: data/sample_orders.csv)",
    )
    parser.add_argument(
        "--db",
        default="output/orders.db",
        help="SQLite database path for the local target (default: output/orders.db)",
    )
    parser.add_argument(
        "--table",
        default="orders",
        help="destination table name (default: orders)",
    )
    parser.add_argument(
        "--quarantine",
        default="output/quarantine.csv",
        help="path for quarantined rows CSV (default: output/quarantine.csv)",
    )
    parser.add_argument(
        "--target",
        choices=["sqlite", "azure-sql"],
        default="sqlite",
        help=(
            "load target (default: sqlite). azure-sql requires the "
            "AZURE_SQL_CONNECTION_STRING environment variable."
        ),
    )
    parser.add_argument(
        "--log-level",
        choices=["DEBUG", "INFO", "WARNING", "ERROR"],
        default="INFO",
        help="logging level (default: INFO)",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    logging.basicConfig(
        level=getattr(logging, args.log_level),
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    try:
        summary = run_pipeline(
            input_path=args.input,
            db_path=args.db,
            table=args.table,
            quarantine_path=args.quarantine,
            target=args.target,
        )
    except (ExtractError, ValueError, RuntimeError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    print(
        f"Done: {summary['total_rows']} row(s) read, "
        f"{summary['loaded_rows']} loaded to {summary['destination']}, "
        f"{summary['quarantined_rows']} quarantined"
        + (f" -> {summary['quarantine_path']}" if summary["quarantine_path"] else "")
    )
    if summary["reason_counts"]:
        print(f"Quarantine reasons: {summary['reason_counts']}")
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
