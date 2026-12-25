from __future__ import annotations

import os
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from typing import Any, Optional

from pos.services.item_service import add_item, parse_amount, update_item


class ItemForm(tk.Toplevel):
    """Window for adding or editing an item."""

    def __init__(self, parent: tk.Misc, categories: list[dict[str, Any]], item: Optional[dict[str, Any]] = None, callback=None):
        super().__init__(parent)
        self.transient(parent)  # always in front of the window that opened it
        self.title("Add Item" if item is None else "Edit Item")
        self.parent = parent
        self.categories = categories
        self.callback = callback
        self.item = item

        self.name_var = tk.StringVar()
        self.category_var = tk.StringVar()
        self.price_var = tk.StringVar()
        self.tax_var = tk.StringVar(value="0")
        self.image_path_var = tk.StringVar()

        ttk.Label(self, text="Item name").grid(row=0, column=0, sticky="w", padx=12, pady=8)
        ttk.Entry(self, textvariable=self.name_var, width=35).grid(row=0, column=1, padx=12, pady=8)

        ttk.Label(self, text="Category").grid(row=1, column=0, sticky="w", padx=12, pady=8)
        category_combo = ttk.Combobox(self, textvariable=self.category_var, state="readonly", values=[c["name"] for c in categories])
        category_combo.grid(row=1, column=1, padx=12, pady=8)

        ttk.Label(self, text="Price").grid(row=2, column=0, sticky="w", padx=12, pady=8)
        ttk.Entry(self, textvariable=self.price_var, width=35).grid(row=2, column=1, padx=12, pady=8)

        ttk.Label(self, text="Tax %").grid(row=3, column=0, sticky="w", padx=12, pady=8)
        ttk.Entry(self, textvariable=self.tax_var, width=35).grid(row=3, column=1, padx=12, pady=8)

        ttk.Label(self, text="Image").grid(row=4, column=0, sticky="w", padx=12, pady=8)
        self.image_entry = ttk.Entry(self, textvariable=self.image_path_var, width=30)
        self.image_entry.grid(row=4, column=1, padx=(12, 0), pady=8)
        ttk.Button(self, text="Browse", command=self.choose_file).grid(row=4, column=2, padx=8, pady=8)

        save_button = ttk.Button(self, text="Save", command=self.save_item)
        save_button.grid(row=5, column=1, sticky="e", padx=12, pady=18)

        if item:
            self.name_var.set(item.get("name", ""))
            self.category_var.set(item.get("category_name", ""))
            self.price_var.set(item.get("price", ""))
            self.tax_var.set(str(item.get("tax_percent", 0)))
            self.image_path_var.set(item.get("image_path") or "")

    def choose_file(self):
        path = filedialog.askopenfilename(filetypes=[("Image Files", "*.png;*.jpg;*.jpeg;*.gif")])
        if path:
            self.image_path_var.set(path)

    def save_item(self):
        name = self.name_var.get().strip()
        category_name = self.category_var.get().strip()
        price = self.price_var.get().strip()
        tax_percent = self.tax_var.get().strip()
        if not name or not category_name or not price:
            messagebox.showerror("Validation error", "Name, category and price are required.")
            return

        try:
            price_value = parse_amount(price, "Price")
            tax_value = parse_amount(tax_percent or 0, "Tax %", "100")
        except ValueError as exc:
            messagebox.showerror("Validation error", str(exc), parent=self)
            return

        category_id = next((c["id"] for c in self.categories if c["name"] == category_name), None)
        if category_id is None:
            messagebox.showerror("Validation error", "Selected category is not valid.")
            return

        item_data = {
            "name": name,
            "category_id": category_id,
            "price": price_value,
            "tax_percent": tax_value,
            "image_path": self.image_path_var.get().strip() or None,
        }

        try:
            if self.item:
                update_item(self.item["id"], item_data)
            else:
                add_item(item_data)
            messagebox.showinfo("Saved", "Item saved successfully.", parent=self)
            if self.callback:
                self.callback()
            self.destroy()
        except Exception as exc:  # pragma: no cover
            messagebox.showerror("Save error", f"Unable to save item: {exc}", parent=self)
