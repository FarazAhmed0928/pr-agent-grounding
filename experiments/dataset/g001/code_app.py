import sqlite3
from typing import Any


def get_orders_by_customer_and_status(
    conn: sqlite3.Connection,
    customer_name: str,
    status: str,
    *,
    case_insensitive: bool = False,
) -> list[dict[str, Any]]:
    """Look up orders in a SQLite database by customer name and status.

    Assumes an `orders` table with at least `id`, `customer_name`, `status`,
    `total_amount`, and `created_at` columns.

    Args:
        conn: An active SQLite connection.
        customer_name: Customer name to match.
        status: Order status to match (e.g., "pending", "shipped", "delivered").
        case_insensitive: If True, match `customer_name` and `status` case-insensitively.

    Returns:
        A list of order dictionaries ordered from newest to oldest.
    """
    previous_row_factory = conn.row_factory
    conn.row_factory = sqlite3.Row

    try:
        if case_insensitive:
            query = """
                SELECT id, customer_name, status, total_amount, created_at
                FROM orders
                WHERE LOWER(customer_name) = LOWER(?)
                  AND LOWER(status) = LOWER(?)
                ORDER BY created_at DESC, id DESC
            """
        else:
            query = """
                SELECT id, customer_name, status, total_amount, created_at
                FROM orders
                WHERE customer_name = ?
                  AND status = ?
                ORDER BY created_at DESC, id DESC
            """

        cursor = conn.execute(query, (customer_name, status))
        return [dict(row) for row in cursor.fetchall()]
    finally:
        conn.row_factory = previous_row_factory