"""Data access for CPV7 items (via OPENQUERY)."""

from __future__ import annotations

import pyodbc

from product import Product

_ITEM_SELECT = """
    ItemNumber,
    Description1,
    Description2,
    Category,
    Subcategory,
    Vendor,
    RegularPrice,
    QtyOnHand,
    QtyCommitted,
    QtyOnOrder,
    StockUnit,
    Weight,
    ActiveDiscontinued,
    Ecommerce,
    Taxable
"""


class ProductRepository:
    def __init__(self, db_cursor: pyodbc.Cursor) -> None:
        self.db_cursor = db_cursor

    def get_by_id(self, item_number: str) -> Product | None:
        """Return one item by ItemNumber, or None if not found."""
        if not item_number or not str(item_number).strip():
            raise ValueError("item_number is required")

        escaped_item_number = str(item_number).replace("'", "''")
        query = f"""
            SELECT
                {_ITEM_SELECT}
            FROM OPENQUERY([CPV7], '
                SELECT
                    {_ITEM_SELECT}
                FROM items
                WHERE ItemNumber = ''{escaped_item_number}''
            ')
        """

        self.db_cursor.execute(query)
        row = self.db_cursor.fetchone()
        if row is None:
            return None
        return Product.from_row(row)


if __name__ == "__main__":
    import json
    import os
    import sys
    from dataclasses import asdict

    from dotenv import load_dotenv

    from db import close_db_connection, get_db_connection

    load_dotenv()

    item_number = "1000000000000000000000000000000000000000"
    connection = get_db_connection()
    try:
        product = ProductRepository(connection.cursor()).get_by_id(item_number)
    except Exception as error:
        print(f"Fetch failed: {error}", file=sys.stderr)
        raise SystemExit(1) from error
    finally:
        close_db_connection(connection)

    if product is None:
        print(f"No product found with ItemNumber: {item_number}", file=sys.stderr)
        raise SystemExit(1)

    payload = asdict(product)
    payload["stock"] = product.stock
    print(json.dumps(payload, indent=2))