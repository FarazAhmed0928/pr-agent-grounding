import sqlite3
from typing import Any


def get_orders(
    db_path: str, customer_name: str, status: str
) -> list[dict[str, Any]]:
    """
    Look up orders in a SQLite database by customer name and status.

    Args:
        db_path: Path to the SQLite database file.
        customer_name: Name of the customer to filter by.
        status: Order status to filter by (e.g., "pending", "shipped").

    Returns:
        A list of dictionaries, where each dictionary represents an order row.
    """
    query = """
        SELECT *
        FROM orders
        WHERE customer_name = ? AND status = ?
    """

    conn = sqlite3.connect(db_path)
    try:
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        cursor.execute(query, (customer_name, status))
        return [dict(row) for row in cursor.fetchall()]
    finally:
        conn.close()
