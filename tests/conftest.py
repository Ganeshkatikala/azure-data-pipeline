"""Shared fixtures. All tests run locally: no Azure, no network."""

import pandas as pd
import pytest


@pytest.fixture
def raw_orders() -> pd.DataFrame:
    """Small raw frame as extract_csv would return it (strings + NaN)."""
    return pd.DataFrame(
        [
            {
                "order_id": "ORD-1",
                "order_date": "2026-11-02",
                "customer_id": "CUST-1",
                "customer_name": " Aisha Khan ",
                "product": "Wireless Mouse",
                "category": "electronics",
                "quantity": "2",
                "unit_price": "£24.99",
                "region": " london ",
                "status": "COMPLETED",
            },
            {
                "order_id": "ORD-2",
                "order_date": "2026-11-03",
                "customer_id": "CUST-2",
                "customer_name": "James Smith",
                "product": "Desk Lamp",
                "category": "Accessories",
                "quantity": "1",
                "unit_price": "19.99",
                "region": "Leeds",
                "status": "pending",
            },
        ]
    )


@pytest.fixture
def sample_csv(tmp_path):
    """Write a CSV with 2 valid rows and 2 bad rows; return its path."""
    path = tmp_path / "orders.csv"
    path.write_text(
        "order_id,order_date,customer_id,customer_name,product,category,"
        "quantity,unit_price,region,status\n"
        "ORD-1,2026-11-02,CUST-1,Aisha Khan,Wireless Mouse,Electronics,2,24.99,London,completed\n"
        "ORD-2,2026-11-03,CUST-2,James Smith,Desk Lamp,Accessories,1,19.99,Leeds,pending\n"
        "ORD-2,2026-11-03,CUST-2,James Smith,Desk Lamp,Accessories,1,19.99,Leeds,pending\n"
        "ORD-3,not-a-date,,Grace Lee,Desk Lamp,Accessories,-1,19.99,London,completed\n",
        encoding="utf-8",
    )
    return path
