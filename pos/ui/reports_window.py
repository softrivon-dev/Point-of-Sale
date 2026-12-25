from __future__ import annotations

import tkinter as tk
from datetime import date
from tkinter import filedialog, messagebox, ttk

from pos.services.order_service import get_daily_sales_report, get_orders
from pos.services.print_service import export_sales_csv


class ReportsWindow(tk.Toplevel):
    """Sales of one day: totals, best sellers and every order."""

    def __init__(self, parent):
        super().__init__(parent)
        self.transient(parent)  # always in front of the window that opened it
        self.title("Sales Report")
        self.geometry("900x560")
        self.orders: list[dict] = []

        top = ttk.Frame(self, padding=10)
        top.pack(fill="x")
        ttk.Label(top, text="Date (YYYY-MM-DD)").pack(side="left")
        self.date_var = tk.StringVar(value=date.today().isoformat())
        entry = ttk.Entry(top, textvariable=self.date_var, width=14)
        entry.pack(side="left", padx=6)
        entry.bind("<Return>", lambda event: self.load_report())
        ttk.Button(top, text="Show", command=self.load_report).pack(side="left")
        ttk.Button(top, text="Export CSV", command=self.export_csv).pack(side="right")

        self.summary_var = tk.StringVar()
        ttk.Label(self, textvariable=self.summary_var, font=("Segoe UI", 11, "bold")).pack(anchor="w", padx=12, pady=(0, 8))

        body = ttk.Frame(self)
        body.pack(fill="both", expand=True, padx=10, pady=(0, 10))
        self.orders_tree = self._table(body, (
            ("order", "Order", 150), ("time", "Time", 60), ("type", "Type", 80), ("table", "Table", 60),
            ("cashier", "Cashier", 90), ("payment", "Payment", 70), ("total", "Total", 90),
        ))
        self.items_tree = self._table(body, (("item", "Best sellers", 150), ("qty", "Sold", 60)))
        self.load_report()

    @staticmethod
    def _table(parent, columns):
        tree = ttk.Treeview(parent, columns=[c[0] for c in columns], show="headings")
        for key, text, width in columns:
            tree.heading(key, text=text)
            tree.column(key, width=width, anchor="e" if key in {"total", "qty"} else "w")
        tree.pack(side="left", fill="both", expand=True, padx=(0, 6))
        return tree

    def load_report(self):
        try:
            day = date.fromisoformat(self.date_var.get().strip()).isoformat()
        except ValueError:
            messagebox.showerror("Check the date", "Type the date as YYYY-MM-DD, for example 2026-12-25.", parent=self)
            return
        report = get_daily_sales_report(day)
        self.orders = get_orders(day, day)

        paid = {method: row["total_sales"] for method, row in report["by_payment"].items()}
        self.summary_var.set(
            f"{report['summary']['orders_count']} orders     Total {report['summary']['total_sales']:,.2f}     "
            f"Cash {paid.get('cash', 0):,.2f}     Card {paid.get('card', 0):,.2f}"
        )
        self.orders_tree.delete(*self.orders_tree.get_children())
        for order in self.orders:
            self.orders_tree.insert("", "end", values=(
                order["order_number"], f"{order['created_at']:%H:%M}", order["order_type"], order["table_no"] or "",
                order["cashier_name"], order["payment_method"], f"{order['total']:.2f}",
            ))
        self.items_tree.delete(*self.items_tree.get_children())
        for item in report["top_items"]:
            self.items_tree.insert("", "end", values=(item["item_name"], item["sold_qty"]))

    def export_csv(self):
        path = filedialog.asksaveasfilename(
            parent=self, defaultextension=".csv", filetypes=[("CSV", "*.csv")], initialfile=f"sales-{self.date_var.get().strip()}.csv"
        )
        if not path:
            return
        try:
            export_sales_csv(self.orders, path)
        except OSError as exc:
            messagebox.showerror("Not saved", f"The file could not be saved: {exc}", parent=self)
            return
        messagebox.showinfo("Saved", f"Saved to {path}", parent=self)
