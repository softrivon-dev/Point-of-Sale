from __future__ import annotations

import tkinter as tk
from tkinter import messagebox, ttk

from pos.services.order_service import get_held_orders, take_held_order


class HeldOrdersWindow(tk.Toplevel):
    """Orders put on hold, to resume or delete."""

    def __init__(self, parent, on_resume):
        super().__init__(parent)
        self.transient(parent)  # always in front of the window that opened it
        self.title("Held Orders")
        self.geometry("680x360")
        self.on_resume = on_resume

        columns = (("time", "Held at", 130), ("type", "Type", 80), ("table", "Table", 70),
                   ("customer", "Customer", 140), ("total", "Total", 90), ("cashier", "Cashier", 100))
        self.tree = ttk.Treeview(self, columns=[c[0] for c in columns], show="headings")
        for key, text, width in columns:
            self.tree.heading(key, text=text)
            self.tree.column(key, width=width, anchor="e" if key == "total" else "w")
        self.tree.pack(fill="both", expand=True, padx=10, pady=10)
        self.tree.bind("<Double-1>", lambda event: self.resume())

        buttons = ttk.Frame(self)
        buttons.pack(fill="x", padx=10, pady=(0, 10))
        ttk.Button(buttons, text="Resume", command=self.resume).pack(side="left")
        ttk.Button(buttons, text="Delete", command=self.delete).pack(side="left", padx=6)
        self.load_orders()

    def load_orders(self):
        self.tree.delete(*self.tree.get_children())
        for held in get_held_orders():
            self.tree.insert("", "end", iid=str(held["id"]), values=(
                f"{held['created_at']:%Y-%m-%d %H:%M}", held["order_type"], held["table_no"] or "",
                held["customer_name"] or "", f"{held['total']:.2f}", held["cashier_name"],
            ))

    def _take(self) -> dict | None:
        held = take_held_order(int(self.tree.selection()[0]))
        if held is None:
            messagebox.showinfo("Already taken", "Another till has already opened this order.", parent=self)
            self.load_orders()
        return held

    def resume(self):
        if self.tree.selection():
            held = self._take()
            if held:
                self.destroy()
                self.on_resume(held)

    def delete(self):
        if self.tree.selection() and messagebox.askyesno("Delete held order", "Delete this order? It has not been paid.", parent=self):
            self._take()
            self.load_orders()
