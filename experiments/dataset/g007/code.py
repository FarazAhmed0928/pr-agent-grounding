import sqlite3
from typing import Any


class InventoryError(Exception):
    """Base exception for inventory operations."""


class InsufficientStockError(InventoryError):
    """Raised when a sale exceeds available stock."""


class ProductNotFoundError(InventoryError):
    """Raised when a product ID does not exist."""


class InventorySystem:
    # Whitelist of allowed sort columns mapped to actual SQL column names
    SORT_COLUMNS = {
        "id": "id",
        "name": "name",
        "price": "price",
        "stock": "stock",
    }

    def __init__(self, db_path: str = "inventory.db") -> None:
        self.conn = sqlite3.connect(db_path)
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA foreign_keys = ON;")
        self._init_db()

    def _init_db(self) -> None:
        with self.conn:
            self.conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS products (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL UNIQUE,
                    price REAL NOT NULL CHECK (price >= 0),
                    stock INTEGER NOT NULL CHECK (stock >= 0)
                );

                CREATE TABLE IF NOT EXISTS sales (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    product_id INTEGER NOT NULL,
                    quantity INTEGER NOT NULL CHECK (quantity > 0),
                    unit_price REAL NOT NULL,
                    sold_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (product_id) REFERENCES products(id)
                );
                """
            )

    def add_product(self, name: str, price: float, stock: int = 0) -> int:
        """Add a new product and return its generated ID."""
        clean_name = name.strip()
        if not clean_name:
            raise ValueError("Product name cannot be empty.")
        if price < 0:
            raise ValueError("Price cannot be negative.")
        if stock < 0:
            raise ValueError("Initial stock cannot be negative.")

        try:
            with self.conn:
                cursor = self.conn.execute(
                    "INSERT INTO products (name, price, stock) VALUES (?, ?, ?)",
                    (clean_name, price, stock),
                )
                return int(cursor.lastrowid)
        except sqlite3.IntegrityError as exc:
            raise InventoryError(f"Product '{clean_name}' already exists.") from exc

    def record_sale(self, product_id: int, quantity: int) -> int:
        """
        Record a sale and atomically reduce stock.
        Returns the generated sale ID.
        """
        if quantity <= 0:
            raise ValueError("Sale quantity must be greater than zero.")

        with self.conn:
            row = self.conn.execute(
                "SELECT price, stock FROM products WHERE id = ?",
                (product_id,),
            ).fetchone()

            if row is None:
                raise ProductNotFoundError(f"Product ID {product_id} not found.")

            # Atomic conditional update prevents race conditions or negative stock
            updated = self.conn.execute(
                """
                UPDATE products
                SET stock = stock - ?
                WHERE id = ? AND stock >= ?
                """,
                (quantity, product_id, quantity),
            )

            if updated.rowcount == 0:
                raise InsufficientStockError(
                    f"Insufficient stock for product ID {product_id} "
                    f"(requested {quantity}, available {row['stock']})."
                )

            cursor = self.conn.execute(
                """
                INSERT INTO sales (product_id, quantity, unit_price)
                VALUES (?, ?, ?)
                """,
                (product_id, quantity, row["price"]),
            )
            return int(cursor.lastrowid)

    def search_products(
        self,
        name_query: str = "",
        sort_by: str = "name",
        descending: bool = False,
    ) -> list[dict[str, Any]]:
        """
        Search products by partial name (case-insensitive) and sort by a
        whitelisted column.
        """
        column = self.SORT_COLUMNS.get(sort_by.lower())
        if column is None:
            valid = ", ".join(self.SORT_COLUMNS)
            raise ValueError(f"Invalid sort column '{sort_by}'. Choose from: {valid}")

        direction = "DESC" if descending else "ASC"
        pattern = f"%{name_query.strip()}%"

        # Safe to interpolate column and direction because both are strictly whitelisted
        sql = f"""
            SELECT id, name, price, stock
            FROM products
            WHERE name LIKE ? COLLATE NOCASE
            ORDER BY {column} {direction}, id ASC
        """
        rows = self.conn.execute(sql, (pattern,)).fetchall()
        return [dict(row) for row in rows]

    def close(self) -> None:
        self.conn.close()


if __name__ == "__main__":
    # Example interactive/demo usage using an in-memory database
    inv = InventorySystem(":memory:")

    try:
        p1 = inv.add_product("Wireless Mouse", 25.99, 15)
        p2 = inv.add_product("Mechanical Keyboard", 89.50, 8)
        p3 = inv.add_product("USB-C Mouse Pad", 14.00, 30)

        sale_id = inv.record_sale(p1, 3)
        print(f"Recorded sale #{sale_id} for Wireless Mouse (qty 3).")

        print("\nSearch 'mouse', sorted by price (descending):")
        for item in inv.search_products("mouse", sort_by="price", descending=True):
            print(item)

        print("\nAll products, sorted by stock (ascending):")
        for item in inv.search_products("", sort_by="stock", descending=False):
            print(item)

        # Demonstrate stock protection
        print("\nAttempting to sell 100 Mechanical Keyboards...")
        inv.record_sale(p2, 100)
    except InventoryError as err:
        print(f"Inventory error handled: {err}")
    finally:
        inv.close()
