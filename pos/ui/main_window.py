from __future__ import annotations

import os
import tkinter as tk
from datetime import datetime
from tkinter import messagebox, ttk

from pos.database.connection import get_db_connection
from pos.services.item_service import delete_item, get_categories, get_items
from pos.services.order_service import create_order
from pos.services.print_service import build_slip_lines, generate_pdf_slip
from pos.ui.item_form import ItemForm
from pos.ui.cart_panel import CartPanel
from pos.ui.settings_window import SettingsWindow


class MainWindow(tk.Tk):
    """Main POS sales dashboard."""

    def __init__(self, user: dict):
        super().__init__()
        self.user = user
        self.title("Restaurant POS")
        self.geometry("1280x760")
        self.minsize(1100, 700)

        self.current_category_id = None
        self.can_manage_items = user["role"] in {"admin", "manager"}

        self.company = self._load_company_settings()

        self.toolbar = ttk.Frame(self, padding=(10, 10, 10, 0))
        self.toolbar.pack(fill="x")
        ttk.Label(self.toolbar, text="Order Type", font=("Segoe UI", 10, "bold")).pack(side="left", padx=(8, 4))
        self.order_type_var = tk.StringVar(value="dine-in")
        self.order_type_combo = ttk.Combobox(self.toolbar, textvariable=self.order_type_var, values=["dine-in", "takeaway", "delivery"], width=12, state="readonly")
        self.order_type_combo.pack(side="left", padx=(0, 12))

        ttk.Label(self.toolbar, text="Table").pack(side="left")
        self.table_var = tk.StringVar(value="")
        ttk.Entry(self.toolbar, textvariable=self.table_var, width=10).pack(side="left", padx=(6, 12))

        ttk.Label(self.toolbar, text="Customer").pack(side="left")
        self.customer_var = tk.StringVar(value="")
        ttk.Entry(self.toolbar, textvariable=self.customer_var, width=18).pack(side="left", padx=(6, 12))

        ttk.Label(self.toolbar, text="Payment").pack(side="left")
        self.payment_var = tk.StringVar(value="cash")
        ttk.Combobox(self.toolbar, textvariable=self.payment_var, values=["cash", "card"], state="readonly", width=10).pack(side="left", padx=(6, 12))

        ttk.Label(self.toolbar, text="Cash Received").pack(side="left")
        self.cash_received_var = tk.StringVar(value="0.00")
        ttk.Entry(self.toolbar, textvariable=self.cash_received_var, width=12).pack(side="left", padx=(6, 12))

        self.hold_btn = ttk.Button(self.toolbar, text="Hold Order", command=self.hold_order)
        self.hold_btn.pack(side="left", padx=2)
        self.clear_btn = ttk.Button(self.toolbar, text="Clear", command=self.clear_cart)
        self.clear_btn.pack(side="left", padx=2)
        self.pay_btn = ttk.Button(self.toolbar, text="Pay & Print", command=self.pay_and_print)
        self.pay_btn.pack(side="left", padx=2)

        if self.can_manage_items:
            ttk.Button(self.toolbar, text="Settings", command=self.open_settings).pack(side="right", padx=6)

        self.bind("<Control-h>", lambda event: self.hold_order())
        self.bind("<Control-c>", lambda event: self.clear_cart())
        self.bind("<Control-p>", lambda event: self.pay_and_print())

        content = ttk.Panedwindow(self, orient="horizontal")
        content.pack(fill="both", expand=True, padx=10, pady=10)

        left = ttk.Frame(content, width=420)
        content.add(left, weight=1)
        right = ttk.Frame(content, width=760)
        content.add(right, weight=2)

        self.cart_panel = CartPanel(left)
        self.cart_panel.pack(fill="both", expand=True)

        search_frame = ttk.Frame(right)
        search_frame.pack(fill="x", padx=10, pady=(0, 10))
        ttk.Label(search_frame, text="Search").pack(side="left")
        self.search_var = tk.StringVar()
        ttk.Entry(search_frame, textvariable=self.search_var, width=30).pack(side="left", padx=(6, 10))
        ttk.Button(search_frame, text="Refresh", command=self.refresh_items).pack(side="left")
        if self.can_manage_items:
            ttk.Button(search_frame, text="Add Item", command=self.add_item_dialog).pack(side="right")

        self.category_tabs = ttk.Frame(right)
        self.category_tabs.pack(fill="x", padx=10, pady=(0, 10))

        self.item_tree = ttk.Treeview(right, columns=("name", "price", "category"), show="headings", height=18)
        self.item_tree.heading("name", text="Item")
        self.item_tree.heading("price", text="Price")
        self.item_tree.heading("category", text="Category")
        self.item_tree.column("name", width=280, anchor="w")
        self.item_tree.column("price", width=90, anchor="e")
        self.item_tree.column("category", width=160, anchor="w")
        self.item_tree.pack(fill="both", expand=True, padx=10)
        self.item_tree.bind("<Double-1>", self.on_item_double_click)

        self.context_menu = tk.Menu(self, tearoff=0)
        self.context_menu.add_command(label="Edit", command=self.edit_selected_item)
        self.context_menu.add_command(label="Delete", command=self.delete_selected_item)
        self.item_tree.bind("<Button-3>", self.show_context_menu)

        self.load_categories()
        self.load_items()

    def _load_company_settings(self):
        connection = get_db_connection()
        try:
            cursor = connection.cursor(dictionary=True)
            cursor.execute("SELECT * FROM company_settings ORDER BY id DESC LIMIT 1")
            return cursor.fetchone() or {}
        finally:
            connection.close()

    def hold_order(self):
        messagebox.showinfo("Hold Order", "Order held successfully.")

    def clear_cart(self):
        self.cart_panel.clear()

    def add_item_dialog(self):
        categories = get_categories()
        item_window = ItemForm(self, categories, callback=self.refresh_items)
        item_window.grab_set()

    def load_categories(self):
        for widget in self.category_tabs.winfo_children():
            widget.destroy()
        categories = get_categories()
        self.category_buttons = []
        all_button = ttk.Button(self.category_tabs, text="All", command=lambda: self.select_category(None))
        all_button.pack(side="left", padx=(0, 8))
        self.category_buttons.append(all_button)
        for category in categories:
            button = ttk.Button(self.category_tabs, text=category["name"], command=lambda cat_id=category["id"]: self.select_category(cat_id))
            button.pack(side="left", padx=2)
            self.category_buttons.append(button)

    def select_category(self, category_id):
        self.current_category_id = category_id
        self.load_items()

    def load_items(self):
        search_term = self.search_var.get().strip()
        items = get_items(category_id=self.current_category_id, search_text=search_term)
        self.item_tree.delete(*self.item_tree.get_children())
        for item in items:
            self.item_tree.insert("", "end", values=(item["name"], f"{float(item['price']):.2f}", item.get("category_name", ""),), iid=item["id"])
        if not self.can_manage_items:
            self.context_menu.entryconfig("Edit", state="disabled")
            self.context_menu.entryconfig("Delete", state="disabled")

    def refresh_items(self):
        self.load_categories()
        self.load_items()

    def on_item_double_click(self, event):
        selection = self.item_tree.selection()
        if not selection:
            return
        item_id = int(selection[0])
        item = next((row for row in get_items() if row["id"] == item_id), None)
        if item:
            self.cart_panel.add_item(item)

    def show_context_menu(self, event):
        if not self.can_manage_items:
            return
        item_id = self.item_tree.identify_row(event.y)
        if item_id:
            self.item_tree.selection_set(item_id)
            self.context_menu.post(event.x_root, event.y_root)

    def edit_selected_item(self):
        if not self.can_manage_items:
            return
        selected = self.item_tree.selection()
        if not selected:
            return
        item_id = int(selected[0])
        item = next((row for row in get_items() if row["id"] == item_id), None)
        if item:
            categories = get_categories()
            form = ItemForm(self, categories, item=item, callback=self.refresh_items)
            form.grab_set()

    def delete_selected_item(self):
        if not self.can_manage_items:
            return
        selected = self.item_tree.selection()
        if not selected:
            return
        item_id = int(selected[0])
        if messagebox.askyesno("Confirm delete", "Soft delete this item? Old orders remain intact."):
            delete_item(item_id)
            self.refresh_items()

    def pay_and_print(self):
        cart = self.cart_panel.get_cart()
        if not cart:
            messagebox.showerror("Empty cart", "Add at least one item to the cart before payment.")
            return

        subtotal = sum(float(item["unit_price"]) * int(item["qty"]) for item in cart)
        tax = sum((float(item["unit_price"]) * int(item["qty"]) * float(item.get("tax_percent", 0)) / 100.0) for item in cart)
        total = subtotal + tax
        cash_received = float(self.cash_received_var.get() or 0.00)
        if self.payment_var.get() == "cash" and cash_received < total:
            messagebox.showerror("Payment Error", "Cash received is less than the total due.")
            return

        order_payload = {
            "order_type": self.order_type_var.get(),
            "table_no": self.table_var.get(),
            "customer_name": self.customer_var.get(),
            "payment_method": self.payment_var.get(),
            "paid_amount": cash_received,
            "discount": 0.0,
        }
        result = create_order(order_payload, cart, self.user["id"])

        order = {
            "order_number": result["order_number"],
            "subtotal": result["subtotal"],
            "tax": result["tax"],
            "discount": result["discount"],
            "total": result["total"],
            "paid_amount": result["paid_amount"],
            "change_amount": result["change_amount"],
            "payment_method": self.payment_var.get(),
            "cashier_name": self.user["username"],
            "order_type": self.order_type_var.get(),
            "table_no": self.table_var.get(),
            "items": cart,
        }

        labels = ["CUSTOMER SLIP", "COUNTER SLIP 2", "KITCHEN SLIP"]
        generated_files = []
        for label in labels:
            pdf_path = generate_pdf_slip(order, self.company, label)
            generated_files.append(pdf_path)

        messagebox.showinfo("Payment complete", f"Order {result['order_number']} paid successfully.\n{len(generated_files)} slips generated.")
        self.cart_panel.clear()


if __name__ == "__main__":
    app = MainWindow({"id": 1, "username": "admin", "role": "admin"})
    app.mainloop()
