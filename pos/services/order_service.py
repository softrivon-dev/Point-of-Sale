from __future__ import annotations

import json
import logging
from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from typing import Any, Optional

from mysql.connector import DatabaseError

from pos.database.connection import get_db_connection

logger = logging.getLogger(__name__)


CENT = Decimal("0.01")
# MySQL "deadlock" and "lock wait timeout": nothing was saved, so trying again is safe.
RETRY_ERRORS = {1213, 1205}


def _money(value: Any) -> Decimal:
    return Decimal(str(value)).quantize(CENT, rounding=ROUND_HALF_UP)


def _next_order_number(cursor) -> str:
    """Reserve the next number, ORD-YYYYMMDD-0001.

    Runs inside the order's own transaction. The counter row stays locked until
    the order is saved, so another till waits for its turn.
    """

    today = date.today()
    prefix = f"ORD-{today:%Y%m%d}-"
    bump = "UPDATE order_counters SET last_number = LAST_INSERT_ID(last_number + 1) WHERE order_day = %s"
    cursor.execute(bump, (today,))
    if cursor.rowcount == 0:
        # First order of the day (or first since upgrading): continue after existing orders.
        cursor.execute(
            "SELECT COALESCE(MAX(CAST(SUBSTRING_INDEX(order_number, '-', -1) AS UNSIGNED)), 0) AS last_number "
            "FROM orders WHERE order_number LIKE %s",
            (prefix + "%",),
        )
        last_number = int(cursor.fetchone()["last_number"])
        cursor.execute(
            "INSERT IGNORE INTO order_counters (order_day, last_number) VALUES (%s, %s)", (today, last_number)
        )
        cursor.execute(bump, (today,))
    cursor.execute("SELECT LAST_INSERT_ID() AS number")
    return f"{prefix}{int(cursor.fetchone()['number']):04d}"


def calculate_totals(cart_items: list[dict[str, Any]]) -> dict[str, Decimal]:
    """Compute subtotal, tax, discount, and total from the cart."""

    subtotal = Decimal("0.00")
    tax_total = Decimal("0.00")
    for item in cart_items:
        line = _money(item["unit_price"]) * int(item["qty"])
        subtotal += line
        tax_total += _money(line * Decimal(str(item.get("tax_percent", 0))) / 100)
    return {
        "subtotal": subtotal,
        "tax": tax_total,
        "discount": Decimal("0.00"),
        "total": subtotal + tax_total,
    }


def create_order(order_payload: dict[str, Any], cart_items: list[dict[str, Any]], cashier_id: int) -> dict[str, Any]:
    """Insert an order together with its order-items in one transaction."""

    for attempt in range(3):
        try:
            return _create_order(order_payload, cart_items, cashier_id)
        except DatabaseError as exc:
            if exc.errno not in RETRY_ERRORS or attempt == 2:
                raise
            logger.warning("Order was not saved (%s); trying again", exc)
    raise AssertionError("unreachable")


def _create_order(order_payload: dict[str, Any], cart_items: list[dict[str, Any]], cashier_id: int) -> dict[str, Any]:
    if not cart_items:
        raise ValueError("The cart is empty.")

    totals = calculate_totals(cart_items)
    discount = _money(order_payload.get("discount", 0))
    total = totals["total"] - discount
    payment_method = order_payload.get("payment_method", "cash")
    if payment_method == "card":
        paid_amount = total  # a card is always charged the exact amount
    else:
        paid_amount = _money(order_payload.get("paid_amount", total))
        if paid_amount < total:
            raise ValueError("Cash received is less than the total due.")
    change_amount = paid_amount - total

    connection = get_db_connection()
    try:
        cursor = connection.cursor(dictionary=True)
        order_number = _next_order_number(cursor)
        cursor.execute(
            "INSERT INTO orders (order_number, order_type, table_no, customer_name, subtotal, tax, discount, total, paid_amount, change_amount, payment_method, cashier_id) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)",
            (
                order_number,
                order_payload.get("order_type", "takeaway"),
                order_payload.get("table_no") or None,
                order_payload.get("customer_name") or None,
                totals["subtotal"],
                totals["tax"],
                discount,
                total,
                paid_amount,
                change_amount,
                payment_method,
                cashier_id,
            ),
        )
        order_id = cursor.lastrowid

        for item in cart_items:
            unit_price = _money(item["unit_price"])
            line = unit_price * int(item["qty"])
            line_tax = _money(line * Decimal(str(item.get("tax_percent", 0))) / 100)
            cursor.execute(
                "INSERT INTO order_items (order_id, item_id, item_name, qty, unit_price, line_total, notes) VALUES (%s, %s, %s, %s, %s, %s, %s)",
                (order_id, item["item_id"], item["item_name"], item["qty"], unit_price, line + line_tax, item.get("notes")),
            )

        connection.commit()
        return {
            "order_id": order_id,
            "order_number": order_number,
            "subtotal": totals["subtotal"],
            "tax": totals["tax"],
            "discount": discount,
            "total": total,
            "paid_amount": paid_amount,
            "change_amount": change_amount,
        }
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def hold_order(order_info: dict[str, Any], cart_items: list[dict[str, Any]], cashier_id: int) -> int:
    """Put an unpaid order aside and return its id."""

    if not cart_items:
        raise ValueError("The cart is empty.")
    connection = get_db_connection()
    try:
        cursor = connection.cursor()
        cursor.execute(
            "INSERT INTO held_orders (order_type, table_no, customer_name, cart_json, total, cashier_id) VALUES (%s, %s, %s, %s, %s, %s)",
            (
                order_info.get("order_type", "takeaway"),
                order_info.get("table_no") or None,
                order_info.get("customer_name") or None,
                json.dumps(cart_items, default=str),
                calculate_totals(cart_items)["total"],
                cashier_id,
            ),
        )
        connection.commit()
        return cursor.lastrowid
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def get_held_orders() -> list[dict[str, Any]]:
    """Return orders on hold, oldest first."""

    connection = get_db_connection()
    try:
        cursor = connection.cursor(dictionary=True)
        cursor.execute(
            "SELECT h.id, h.order_type, h.table_no, h.customer_name, h.total, h.created_at, u.username AS cashier_name "
            "FROM held_orders h JOIN users u ON u.id = h.cashier_id ORDER BY h.id ASC"
        )
        return cursor.fetchall()
    finally:
        connection.close()


def take_held_order(held_id: int) -> Optional[dict[str, Any]]:
    """Remove an order from hold and return it; None if another till already took it."""

    connection = get_db_connection()
    try:
        cursor = connection.cursor(dictionary=True)
        cursor.execute("SELECT * FROM held_orders WHERE id = %s FOR UPDATE", (held_id,))
        held = cursor.fetchone()
        if held is not None:
            cursor.execute("DELETE FROM held_orders WHERE id = %s", (held_id,))
            held["cart"] = json.loads(held.pop("cart_json"))
        connection.commit()
        return held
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
        cursor.execute(
            "SELECT payment_method, COUNT(*) AS orders_count, SUM(total) AS total_sales FROM orders WHERE DATE(created_at) = %s GROUP BY payment_method",
            (date_value,),
        )
        by_payment = {row["payment_method"]: row for row in cursor.fetchall()}
        return {"summary": summary, "top_items": top_items, "by_payment": by_payment}
    finally:
        connection.close()
