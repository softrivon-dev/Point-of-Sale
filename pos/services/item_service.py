from __future__ import annotations

import logging
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from typing import Any, Optional

from pos.database.connection import get_db_connection

logger = logging.getLogger(__name__)


def parse_amount(text: Any, label: str, maximum: str = "99999999.99") -> Decimal:
    """Read a number typed by the user; raise ValueError with a clear message."""

    try:
        value = Decimal(str(text).strip().replace(",", ""))
    except InvalidOperation:
        value = Decimal("NaN")
    if not value.is_finite():
        raise ValueError(f"{label} must be a number, for example 250 or 99.50.")
    if value < 0 or value > Decimal(maximum):
        raise ValueError(f"{label} must be between 0 and {maximum}.")
    return value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def _validated(item_data: dict[str, Any]) -> tuple[Decimal, Decimal]:
    return (
        parse_amount(item_data["price"], "Price"),
        parse_amount(item_data.get("tax_percent") or 0, "Tax %", "100"),
    )


def get_categories() -> list[dict[str, Any]]:
    """Fetch all categories."""

    connection = get_db_connection()
    try:
        cursor = connection.cursor(dictionary=True)
        cursor.execute("SELECT id, name FROM categories ORDER BY name ASC")
        return cursor.fetchall()
    finally:
        connection.close()


def get_items(category_id: Optional[int] = None, search_text: Optional[str] = None, include_inactive: bool = False) -> list[dict[str, Any]]:
    """Fetch items with optional filtering."""

    connection = get_db_connection()
    try:
        cursor = connection.cursor(dictionary=True)
        sql = "SELECT i.*, c.name AS category_name FROM items i JOIN categories c ON c.id = i.category_id WHERE 1=1"
        params: list[Any] = []
        if category_id:
            sql += " AND i.category_id = %s"
            params.append(category_id)
        if search_text:
            sql += " AND (i.name LIKE %s OR c.name LIKE %s)"
            search_like = f"%{search_text}%"
            params.extend([search_like, search_like])
        if not include_inactive:
            sql += " AND i.is_active = 1"
        sql += " ORDER BY i.name ASC"
        cursor.execute(sql, params)
        return cursor.fetchall()
    finally:
        connection.close()


def get_item_by_id(item_id: int) -> Optional[dict[str, Any]]:
    """Fetch one item by id."""

    connection = get_db_connection()
    try:
        cursor = connection.cursor(dictionary=True)
        cursor.execute(
            "SELECT i.*, c.name AS category_name FROM items i JOIN categories c ON c.id = i.category_id WHERE i.id = %s LIMIT 1",
            (item_id,),
        )
        return cursor.fetchone()
    finally:
        connection.close()


def add_item(item_data: dict[str, Any]) -> int:
    """Insert a new item and return the new id."""

    price, tax_percent = _validated(item_data)

    connection = get_db_connection()
    try:
        cursor = connection.cursor()
        cursor.execute(
            "INSERT INTO items (name, category_id, price, tax_percent, image_path, is_active) VALUES (%s, %s, %s, %s, %s, %s)",
            (
                item_data["name"],
                item_data["category_id"],
                price,
                tax_percent,
                item_data.get("image_path"),
                1,
            ),
        )
        connection.commit()
        return cursor.lastrowid
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def update_item(item_id: int, item_data: dict[str, Any]) -> None:
    """Update item fields."""

    price, tax_percent = _validated(item_data)

    connection = get_db_connection()
    try:
        cursor = connection.cursor()
        cursor.execute(
            "UPDATE items SET name = %s, category_id = %s, price = %s, tax_percent = %s, image_path = %s WHERE id = %s",
            (
                item_data["name"],
                item_data["category_id"],
                price,
                tax_percent,
                item_data.get("image_path"),
                item_id,
            ),
        )
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def delete_item(item_id: int) -> None:
    """Soft delete an item by marking it inactive."""

    connection = get_db_connection()
    try:
        cursor = connection.cursor()
        cursor.execute("UPDATE items SET is_active = 0 WHERE id = %s", (item_id,))
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()
