from __future__ import annotations

import csv
import shutil
import subprocess
import sys
import textwrap
from datetime import datetime
from decimal import Decimal
from pathlib import Path
from typing import Any

from reportlab.lib.units import mm
from reportlab.pdfgen import canvas

from pos.config import settings

try:
    import win32print
except ImportError:  # not Windows
    win32print = None

CUSTOMER_SLIP = "CUSTOMER SLIP"
COUNTER_SLIP = "COUNTER SLIP"
KITCHEN_SLIP = "KITCHEN SLIP"

WIDTH = 42  # characters per line on an 80 mm receipt printer


def _wrap(text: str, width: int = WIDTH) -> list[str]:
    return textwrap.wrap(text, width) or [""]


def _amount(label: str, value: Any) -> str:
    return f"{label:<20}{Decimal(str(value or 0)):>{WIDTH - 20},.2f}"


def build_slip_lines(company: dict[str, Any], order: dict[str, Any], label: str) -> list[str]:
    """Build the text of a slip. The kitchen slip has what to cook, and no prices."""

    created_at = order.get("created_at") or datetime.now()
    lines = ["=" * WIDTH, label.center(WIDTH), "=" * WIDTH]
    kitchen = label == KITCHEN_SLIP

    if kitchen:
        lines.append(f"Order: {order.get('order_number') or '-'}")
        lines.append(f"Time:  {created_at:%Y-%m-%d %H:%M}")
        lines.append(f"Type:  {(order.get('order_type') or '-').upper()}")
        if order.get("table_no"):
            lines.append(f"TABLE: {order['table_no']}")
        if order.get("customer_name"):
            lines += _wrap(f"Customer: {order['customer_name']}")
        lines.append("-" * WIDTH)
        for item in order.get("items") or []:
            name = _wrap(str(item.get("item_name") or "Item"), WIDTH - 6)
            lines.append(f"{int(item.get('qty', 0)):>3} x {name[0]}")
            lines += [" " * 6 + part for part in name[1:]]
            if item.get("notes"):
                lines += [" " * 6 + part for part in _wrap(f"Note: {item['notes']}", WIDTH - 6)]
        lines.append("-" * WIDTH)
        return lines

    for text in (company.get("company_name") or "POS Shop", company.get("address")):
        if text:
            lines += [part.center(WIDTH) for part in _wrap(text)]
    for name, key in (("Phone", "phone"), ("Email", "email"), ("Tax/NTN", "tax_number")):
        if company.get(key):
            lines += _wrap(f"{name}: {company[key]}")
    lines.append("-" * WIDTH)
    lines.append(f"Order:   {order.get('order_number') or '-'}")
    lines.append(f"Date:    {created_at:%Y-%m-%d %H:%M}")
    lines.append(f"Cashier: {order.get('cashier_name') or '-'}")
    lines.append(f"Type:    {order.get('order_type') or '-'}")
    if order.get("table_no"):
        lines.append(f"Table:   {order['table_no']}")
    if order.get("customer_name"):
        lines += _wrap(f"Customer: {order['customer_name']}")
    lines.append("-" * WIDTH)
    lines.append(f"{'Item':<16} {'Qty':>3} {'Price':>10} {'Total':>10}")
    for item in order.get("items") or []:
        name = _wrap(str(item.get("item_name") or "Item"), 16)
        qty = int(item.get("qty", 0))
        unit_price = Decimal(str(item.get("unit_price", 0)))
        lines.append(f"{name[0]:<16} {qty:>3} {unit_price:>10,.2f} {unit_price * qty:>10,.2f}")
        lines += name[1:]
    lines.append("-" * WIDTH)
    currency = company.get("currency") or ""
    lines.append(_amount("Subtotal", order.get("subtotal")))
    lines.append(_amount("Tax", order.get("tax")))
    if Decimal(str(order.get("discount") or 0)):
        lines.append(_amount("Discount", order.get("discount")))
    lines.append(_amount(f"TOTAL {currency}".strip(), order.get("total")))
    lines.append(_amount(f"Paid ({order.get('payment_method') or 'cash'})", order.get("paid_amount")))
    lines.append(_amount("Change", order.get("change_amount")))
    lines.append("")
    lines += [part.center(WIDTH) for part in _wrap(company.get("footer_message") or "Thank you")]
    if company.get("website"):
        lines += [part.center(WIDTH) for part in _wrap(company["website"])]
    if settings.powered_by:
        lines += [part.center(WIDTH) for part in _wrap(f"Powered by {settings.powered_by}")]
    return lines


def generate_pdf_slip(order: dict[str, Any], company: dict[str, Any], label: str, folder: str | None = None) -> str:
    """Save a slip as an 80 mm wide PDF and return its path."""

    target_dir = Path(folder or settings.export_dir)
    target_dir.mkdir(parents=True, exist_ok=True)
    file_path = target_dir / f"{order.get('order_number', 'order')}-{label.lower().replace(' ', '_')}.pdf"

    lines = build_slip_lines(company, order, label)
    line_height = 4 * mm
    height = line_height * len(lines) + 12 * mm
    pdf = canvas.Canvas(str(file_path), pagesize=(80 * mm, height))
    pdf.setTitle(f"{label} - {order.get('order_number')}")
    # 42 Courier characters (0.6 em each) fill the 72 mm printable width
    pdf.setFont("Courier-Bold", 72 * mm / (WIDTH * 0.6))
    y = height - 8 * mm
    for line in lines:
        pdf.drawString(4 * mm, y, line)
        y -= line_height
    pdf.save()
    return str(file_path)


def list_printers() -> list[str]:
    """Names of the printers installed on this computer."""

    if win32print is not None:
        flags = win32print.PRINTER_ENUM_LOCAL | win32print.PRINTER_ENUM_CONNECTIONS
        return sorted(printer[2] for printer in win32print.EnumPrinters(flags))
    if shutil.which("lpstat"):
        result = subprocess.run(["lpstat", "-e"], capture_output=True, text=True, timeout=10)
        return sorted(line.strip() for line in result.stdout.splitlines() if line.strip())
    return []


def print_lines(lines: list[str], printer: str, title: str) -> None:
    """Send a slip to a receipt (ESC/POS) printer, then cut the paper."""

    text = "\n".join(lines)
    if win32print is not None:
        data = b"\x1b@" + text.encode("cp437", "replace") + b"\n\n\n\n\n\x1dV\x00"
        handle = win32print.OpenPrinter(printer)
        try:
            win32print.StartDocPrinter(handle, 1, (title, None, "RAW"))
            try:
                win32print.StartPagePrinter(handle)
                win32print.WritePrinter(handle, data)
                win32print.EndPagePrinter(handle)
            finally:
                win32print.EndDocPrinter(handle)
        finally:
            win32print.ClosePrinter(handle)
        return
    if shutil.which("lp"):
        subprocess.run(
            ["lp", "-d", printer, "-t", title], input=text + "\n", text=True, check=True, capture_output=True, timeout=20
        )
        return
    raise RuntimeError(f"Printing is not available on this computer ({sys.platform}).")


def export_sales_csv(report_rows: list[dict[str, Any]], output_path: str) -> str:
    """Export sales rows to CSV for the daily report."""

    columns = ["order_number", "created_at", "order_type", "table_no", "cashier_name", "payment_method", "total"]
    with open(output_path, "w", newline="", encoding="utf-8-sig") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(report_rows)
    return output_path
