from __future__ import annotations

import csv
import os
from datetime import datetime
from decimal import Decimal
from pathlib import Path
from typing import Any

try:
    from reportlab.lib.pagesizes import A4
    from reportlab.pdfgen import canvas
except Exception:  # pragma: no cover
    canvas = None
    A4 = None

try:
    import win32print
    import win32ui
except Exception:  # pragma: no cover
    win32print = None
    win32ui = None


def build_slip_lines(company: dict[str, Any], order: dict[str, Any], label: str) -> list[str]:
    """Build a printable line list for a given receipt label."""

    lines = [
        "=" * 42,
        label.center(42),
        "=" * 42,
        (company.get("company_name") or "POS Shop").center(42),
        (company.get("address") or "").center(42),
        f"Phone: {company.get('phone') or '-'}",
        f"Email: {company.get('email') or '-'}",
        f"Tax/NTN: {company.get('tax_number') or '-'}",
        f"Order: {order.get('order_number') or '-'}",
        f"Date: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
        f"Cashier: {order.get('cashier_name') or 'N/A'}",
        f"Type: {order.get('order_type') or 'N/A'}",
        f"Table: {order.get('table_no') or '-'}",
        "-" * 42,
    ]

    if order.get("items"):
        for item in order["items"]:
            qty = int(item.get("qty", 0))
            name = (item.get("item_name") or "Item").strip()[:24]
            unit_price = Decimal(str(item.get("unit_price", 0)))
            line_total = Decimal(str(item.get("line_total", 0)))
            if label.startswith("KITCHEN"):
                lines.append(f"{name[:28]:<28} x{qty:>2}")
                if item.get("notes"):
                    lines.append(f"  Note: {item['notes'][:32]}")
            else:
                lines.append(f"{name[:20]:<20} {qty:>2} {unit_price:>8.2f} {line_total:>8.2f}")
    lines.extend(
        [
            "-" * 42,
            f"Subtotal: {Decimal(str(order.get('subtotal', 0))):>12.2f}",
            f"Tax:      {Decimal(str(order.get('tax', 0))):>12.2f}",
            f"Discount: {Decimal(str(order.get('discount', 0))):>12.2f}",
            f"Total:    {Decimal(str(order.get('total', 0))):>12.2f}",
            f"Paid:     {Decimal(str(order.get('paid_amount', 0))):>12.2f}",
            f"Change:   {Decimal(str(order.get('change_amount', 0))):>12.2f}",
            f"Method:   {order.get('payment_method') or 'cash'}",
            (company.get("footer_message") or "Thank you").center(42),
            "Powered by AR Developers Hub".center(42),
            f"Phone: {company.get('phone') or '-'} | Email: {company.get('email') or '-'} | Website: {company.get('website') or 'www.ardevhub.com'}",
        ]
    )
    return lines


def generate_pdf_slip(order: dict[str, Any], company: dict[str, Any], label: str, folder: str = "exports") -> str:
    """Create a PDF receipt; return the local path to the saved file."""

    if canvas is None:
        raise RuntimeError("reportlab is not installed. Install requirements.txt and retry.")

    target_dir = Path(folder)
    target_dir.mkdir(parents=True, exist_ok=True)
    file_path = target_dir / f"{order.get('order_number', 'order')}-{label.lower().replace(' ', '_')}.pdf"

    pdf = canvas.Canvas(str(file_path), pagesize=A4)
    y = 790
    pdf.setTitle(f"{label} - {order.get('order_number')}")
    pdf.setFont("Helvetica-Bold", 14)
    pdf.drawCentredString(300, y, label)
    y -= 28
    pdf.setFont("Helvetica", 9)
    pdf.drawString(50, y, (company.get("company_name") or "POS Shop"))
    y -= 16
    pdf.drawString(50, y, company.get("address") or "")
    y -= 16
    pdf.drawString(50, y, f"Phone: {company.get('phone') or '-'} | Email: {company.get('email') or '-'} | Tax: {company.get('tax_number') or '-'}")
    y -= 16
    pdf.drawString(50, y, f"Order: {order.get('order_number')} | Date: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')} | Cashier: {order.get('cashier_name') or '-'}")
    y -= 20
    pdf.drawString(50, y, "Item                      Qty      Price      Total")
    y -= 18
    if order.get("items"):
        for item in order["items"]:
            row = f"{(item.get('item_name') or 'Item')[:22]:<22} {item.get('qty', 0):>3}  {Decimal(str(item.get('unit_price', 0))):>9.2f}  {Decimal(str(item.get('line_total', 0))):>9.2f}"
            pdf.drawString(50, y, row)
            y -= 16
            if item.get("notes"):
                pdf.drawString(70, y, f"Note: {item.get('notes')}")
                y -= 14
    y -= 12
    pdf.drawString(50, y, "-" * 80)
    y -= 18
    pdf.drawString(50, y, f"Subtotal: {Decimal(str(order.get('subtotal', 0))):.2f}")
    y -= 16
    pdf.drawString(50, y, f"Tax: {Decimal(str(order.get('tax', 0))):.2f}")
    y -= 16
    pdf.drawString(50, y, f"Discount: {Decimal(str(order.get('discount', 0))):.2f}")
    y -= 16
    pdf.drawString(50, y, f"Total Paid: {Decimal(str(order.get('total', 0))):.2f}")
    y -= 16
    pdf.drawString(50, y, f"Payment Method: {order.get('payment_method') or 'cash'}")
    y -= 16
    pdf.drawString(50, y, f"Change Returned: {Decimal(str(order.get('change_amount', 0))):.2f}")
    y -= 20
    pdf.drawString(50, y, company.get("footer_message") or "Thank you")
    y -= 16
    pdf.drawString(50, y, "Powered by AR Developers Hub")
    pdf.drawString(50, y - 14, f"Phone: {company.get('phone') or '-'} | Email: {company.get('email') or '-'} | Website: {company.get('website') or 'www.ardevhub.com'}")
    pdf.save()
    return str(file_path)


def export_sales_csv(report_rows: list[dict[str, Any]], output_path: str) -> str:
    """Export sales rows to CSV for the daily report."""

    with open(output_path, "w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=["order_number", "total", "payment_method", "created_at"])
        writer.writeheader()
        for row in report_rows:
            writer.writerow({
                "order_number": row.get("order_number", ""),
                "total": row.get("total", 0),
                "payment_method": row.get("payment_method", ""),
                "created_at": row.get("created_at", ""),
            })
    return output_path
