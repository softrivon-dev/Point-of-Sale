from __future__ import annotations

import logging
from datetime import date
from decimal import Decimal
from typing import Any

from pos.database.connection import get_db_connection

logger = logging.getLogger(__name__)


def generate_order_number() -> str:
    """Create a unique order number in the format ORD-YYYYMMDD-0001."""

    connection = get_db_connection()
    try:
        cursor = connection.cursor(dictionary=True)
        today = date.today().strftime("%Y%m%d")
        cursor.execute(
            "SELECT COUNT(*) AS count_today FROM orders WHERE DATE(created_at) = CURDATE()",
        )
        row = cursor.fetchone()
        next_number = int((row["count_today"] if row and row["count_today"] else 0) + 1)
        return f"ORD-{today}-{next_number:04d}"
    finally:
        connection.close()


def calculate_totals(cart_items: list[dict[str, Any]]) -> dict[str, Decimal]:
    """Compute subtotal, tax, discount, and total from the cart."""

    subtotal = Decimal("0.00")
    tax_total = Decimal("0.00")
    for item in cart_items:
        unit_price = Decimal(str(item["unit_price"]))
        qty = Decimal(str(item["qty"]))
        tax_percent = Decimal(str(item.get("tax_percent", 0)))
        line_before_tax = unit_price * qty
        item_tax = (line_before_tax * tax_percent / Decimal("100"))
        subtotal += line_before_tax
        tax_total += item_tax
    return {
        "subtotal": subtotal,
        "tax": tax_total,
        "discount": Decimal(str(0.00)),
        "total": subtotal + tax_total,
    }


def create_order(order_payload: dict[str, Any], cart_items: list[dict[str, Any]], cashier_id: int) -> dict[str, Any]:
    """Insert an order together with its order-items in one transaction."""

    totals = calculate_totals(cart_items)
    order_number = generate_order_number()
    subtotal = totals["subtotal"]
    tax_total = totals["tax"]
    discount = Decimal(str(order_payload.get("discount", 0.00)))
    total = subtotal + tax_total - discount
    paid_amount = Decimal(str(order_payload.get("paid_amount", total)))
    change_amount = paid_amount - total if paid_amount > total else Decimal("0.00")

    connection = get_db_connection()
    try:
        cursor = connection.cursor(dictionary=True)
        cursor.execute(
            "INSERT INTO orders (order_number, order_type, table_no, customer_name, subtotal, tax, discount, total, paid_amount, change_amount, payment_method, cashier_id) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)",
            (
                order_number,
                order_payload.get("order_type", "takeaway"),
                order_payload.get("table_no"),
                order_payload.get("customer_name"),
                float(subtotal),
                float(tax_total),
                float(discount),
                float(total),
                float(paid_amount),
                float(change_amount),
                order_payload.get("payment_method", "cash"),
                cashier_id,
            ),
        )
        order_id = cursor.lastrowid

        for item in cart_items:
            item_price = Decimal(str(item["unit_price"]))
            qty = Decimal(str(item["qty"]))
            tax_percent = Decimal(str(item.get("tax_percent", 0)))
            item_tax = (item_price * qty * tax_percent) / Decimal("100")
            line_total = (item_price * qty) + item_tax
            cursor.execute(
                "INSERT INTO order_items (order_id, item_id, item_name, qty, unit_price, line_total, notes) VALUES (%s, %s, %s, %s, %s, %s, %s)",
                (
                    order_id,
                    item["item_id"],
                    item["item_name"],
                    item["qty"],
                    float(item_price),
                    float(line_total),
                    item.get("notes"),
                ),
            )

        connection.commit()
        return {
            "order_id": order_id,
            "order_number": order_number,
            "subtotal": float(subtotal),
            "tax": float(tax_total),
            "discount": float(discount),
            "total": float(total),
            "paid_amount": float(paid_amount),
            "change_amount": float(change_amount),
        }
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def get_order_by_id(order_id: int) -> dict[str, Any]:
    """Fetch a single order and its lines."""

    connection = get_db_connection()
    try:
        cursor = connection.cursor(dictionary=True)
        cursor.execute(
            "SELECT o.*, u.username AS cashier_name FROM orders o JOIN users u ON u.id = o.cashier_id WHERE o.id = %s LIMIT 1",
            (order_id,),
        )
        order = cursor.fetchone()
        if not order:
            return {}
        cursor.execute(
            "SELECT * FROM order_items WHERE order_id = %s ORDER BY id ASC",
            (order_id,),
        )
        order["items"] = cursor.fetchall()
        return order
    finally:
        connection.close()


def get_orders(date_from: str | None = None, date_to: str | None = None, query: str | None = None) -> list[dict[str, Any]]:
    """Return sales history filtered by date and search text."""

    sql = "SELECT o.*, u.username AS cashier_name FROM orders o JOIN users u ON u.id = o.cashier_id WHERE 1=1"
    params: list[Any] = []
    if date_from:
        sql += " AND DATE(o.created_at) >= %s"
        params.append(date_from)
    if date_to:
        sql += " AND DATE(o.created_at) <= %s"
        params.append(date_to)
    if query:
        sql += " AND (o.order_number LIKE %s OR o.customer_name LIKE %s)"
        search_like = f"%{query}%"
        params.extend([search_like, search_like])
    sql += " ORDER BY o.created_at DESC"

    connection = get_db_connection()
    try:
        cursor = connection.cursor(dictionary=True)
        cursor.execute(sql, params)
        return cursor.fetchall()
    finally:
        connection.close()


def get_daily_sales_report(date_value: str) -> dict[str, Any]:
    """Summarize sales for the selected day."""

    connection = get_db_connection()
    try:
        cursor = connection.cursor(dictionary=True)
        cursor.execute(
            "SELECT COUNT(*) AS orders_count, IFNULL(SUM(total), 0) AS total_sales FROM orders WHERE DATE(created_at) = %s",
            (date_value,),
        )
        summary = cursor.fetchone()
        cursor.execute(
            "SELECT item_id, item_name, SUM(qty) AS sold_qty FROM order_items oi JOIN orders o ON o.id = oi.order_id WHERE DATE(o.created_at) = %s GROUP BY item_id, item_name ORDER BY sold_qty DESC LIMIT 10",
            (date_value,),
        )
        top_items = cursor.fetchall()
        return {"summary": summary, "top_items": top_items}
    finally:
        connection.close()
