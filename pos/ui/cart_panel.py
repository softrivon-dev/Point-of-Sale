from __future__ import annotations

import tkinter as tk
from tkinter import ttk


class CartPanel(ttk.Frame):
    """Panel showing the current sales cart."""

    def __init__(self, parent):
        super().__init__(parent)
        self.cart: list[dict] = []

        self.tree = ttk.Treeview(self, columns=("item", "qty", "price", "total"), show="headings", height=14)
        self.tree.heading("item", text="Item")
        self.tree.heading("qty", text="Qty")
        self.tree.heading("price", text="Price")
        self.tree.heading("total", text="Total")
        self.tree.column("item", width=170, anchor="w")
        self.tree.column("qty", width=55, anchor="center")
        self.tree.column("price", width=80, anchor="e")
        self.tree.column("total", width=90, anchor="e")
        self.tree.pack(fill="both", expand=True, padx=10, pady=10)

        action_frame = ttk.Frame(self)
        action_frame.pack(fill="x", padx=10, pady=(0, 8))
        ttk.Button(action_frame, text="- Qty", command=self.decrease_qty).pack(side="left", padx=(0, 6))
        ttk.Button(action_frame, text="+ Qty", command=self.increase_qty).pack(side="left", padx=6)
        ttk.Button(action_frame, text="Remove", command=self.remove_selected).pack(side="left", padx=6)

        self.subtotal_var = tk.StringVar(value="0.00")
        self.tax_var = tk.StringVar(value="0.00")
        self.discount_var = tk.StringVar(value="0.00")
        self.total_var = tk.StringVar(value="0.00")

        totals = ttk.Frame(self)
        totals.pack(fill="x", padx=10, pady=8)
        ttk.Label(totals, text="Subtotal:").grid(row=0, column=0, sticky="e")
        ttk.Label(totals, textvariable=self.subtotal_var).grid(row=0, column=1, sticky="w", padx=(8, 0))
        ttk.Label(totals, text="Tax:").grid(row=1, column=0, sticky="e")
        ttk.Label(totals, textvariable=self.tax_var).grid(row=1, column=1, sticky="w", padx=(8, 0))
        ttk.Label(totals, text="Discount:").grid(row=2, column=0, sticky="e")
        ttk.Label(totals, textvariable=self.discount_var).grid(row=2, column=1, sticky="w", padx=(8, 0))
        ttk.Label(totals, text="Total:").grid(row=3, column=0, sticky="e")
        ttk.Label(totals, textvariable=self.total_var, font=("Segoe UI", 11, "bold")).grid(row=3, column=1, sticky="w", padx=(8, 0))

    def set_cart(self, cart_items: list[dict]):
        self.cart = cart_items
        self.tree.delete(*self.tree.get_children())
        for item in cart_items:
            self.tree.insert("", "end", values=(item["item_name"], item["qty"], f"{float(item['unit_price']):.2f}", f"{float(item['line_total']):.2f}"))
        self.update_totals()

    def add_item(self, item_data: dict):
        for entry in self.cart:
            if entry["item_id"] == item_data["item_id"]:
                entry["qty"] += 1
                entry["line_total"] = float(entry["qty"]) * float(entry["unit_price"])
                entry["notes"] = entry.get("notes", "")
                self.set_cart(self.cart)
                return

        self.cart.append({
            "item_id": item_data["id"],
            "item_name": item_data["name"],
            "qty": 1,
            "unit_price": float(item_data["price"]),
            "tax_percent": float(item_data.get("tax_percent", 0)),
            "line_total": float(item_data["price"]),
            "notes": "",
        })
        self.set_cart(self.cart)

    def increase_qty(self):
        selected = self.tree.selection()
        if not selected:
            return
        item_name = self.tree.item(selected[0], "values")[0]
        for entry in self.cart:
            if entry["item_name"] == item_name:
                entry["qty"] += 1
                entry["line_total"] = float(entry["qty"]) * float(entry["unit_price"])
                self.set_cart(self.cart)
                return

    def decrease_qty(self):
        selected = self.tree.selection()
        if not selected:
            return
        item_name = self.tree.item(selected[0], "values")[0]
        for entry in self.cart:
            if entry["item_name"] == item_name:
                if entry["qty"] > 1:
                    entry["qty"] -= 1
                    entry["line_total"] = float(entry["qty"]) * float(entry["unit_price"])
                else:
                    self.cart.remove(entry)
                self.set_cart(self.cart)
                return

    def remove_selected(self):
        selected = self.tree.selection()
        if not selected:
            return
        item_name = self.tree.item(selected[0], "values")[0]
        self.cart = [entry for entry in self.cart if entry["item_name"] != item_name]
        self.set_cart(self.cart)

    def update_totals(self):
        subtotal = 0.0
        tax = 0.0
        for item in self.cart:
            subtotal += float(item["unit_price"]) * int(item["qty"])
            tax += (float(item["unit_price"]) * int(item["qty"]) * float(item.get("tax_percent", 0)) / 100.0)
        total = subtotal + tax
        self.subtotal_var.set(f"{subtotal:.2f}")
        self.tax_var.set(f"{tax:.2f}")
        self.discount_var.set("0.00")
        self.total_var.set(f"{total:.2f}")

    def clear(self):
        self.cart = []
        self.set_cart([])

    def get_cart(self):
        return self.cart
