from __future__ import annotations

import tkinter as tk
from tkinter import messagebox, ttk

from pos.config import get_printers, save_printers
from pos.database.connection import get_db_connection
from pos.services.print_service import list_printers


class SettingsWindow(tk.Toplevel):
    """Company settings form."""

    def __init__(self, parent, callback=None):
        super().__init__(parent)
        self.transient(parent)  # always in front of the window that opened it
        self.title("Company Settings")
        self.parent = parent
        self.callback = callback

        fields = [
            ("Company name", "company_name"),
            ("Address", "address"),
            ("Phone", "phone"),
            ("Email", "email"),
            ("Tax / NTN", "tax_number"),
            ("Currency", "currency"),
            ("Website", "website"),
            ("Footer message", "footer_message"),
        ]

        self.values = {}
        row = 0
        for label, key in fields:
            ttk.Label(self, text=label).grid(row=row, column=0, sticky="w", padx=12, pady=8)
            entry = ttk.Entry(self, width=52)
            entry.grid(row=row, column=1, padx=12, pady=8)
            self.values[key] = entry
            row += 1

        printers = list_printers()
        self.printers = {}
        for label, current in zip(("Receipt printer", "Kitchen printer"), get_printers()):
            ttk.Label(self, text=label).grid(row=row, column=0, sticky="w", padx=12, pady=8)
            combo = ttk.Combobox(self, width=50, values=["", *printers])
            combo.set(current)
            combo.grid(row=row, column=1, padx=12, pady=8)
            self.printers[label] = combo
            row += 1
        ttk.Label(self, text="Printers are for this computer. Leave empty to only save PDF slips.").grid(
            row=row, column=1, sticky="w", padx=12
        )
        row += 1

        ttk.Button(self, text="Save Settings", command=self.save).grid(row=row, column=1, sticky="e", padx=12, pady=16)
        self.load_settings()

    def load_settings(self):
        connection = get_db_connection()
        try:
            cursor = connection.cursor(dictionary=True)
            cursor.execute("SELECT * FROM company_settings ORDER BY id DESC LIMIT 1")
            settings = cursor.fetchone()
            if not settings:
                return
            for key, value in self.values.items():
                value.insert(0, settings.get(key) or "")
        finally:
            connection.close()

    def save(self):
        payload = {key: value.get().strip() for key, value in self.values.items()}
        connection = get_db_connection()
        try:
            cursor = connection.cursor()
            cursor.execute(
                "INSERT INTO company_settings (id, company_name, address, phone, email, tax_number, currency, website, footer_message) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s) ON DUPLICATE KEY UPDATE company_name = VALUES(company_name), address = VALUES(address), phone = VALUES(phone), email = VALUES(email), tax_number = VALUES(tax_number), currency = VALUES(currency), website = VALUES(website), footer_message = VALUES(footer_message)",
                (
                    1,
                    payload.get("company_name") or "POS Shop",
                    payload.get("address") or None,
                    payload.get("phone") or None,
                    payload.get("email") or None,
                    payload.get("tax_number") or None,
                    payload.get("currency") or "PKR",
                    payload.get("website") or None,
                    payload.get("footer_message") or "Thank you",
                ),
            )
            connection.commit()
            save_printers(self.printers["Receipt printer"].get().strip(), self.printers["Kitchen printer"].get().strip())
            messagebox.showinfo("Saved", "Settings saved.", parent=self)
            if self.callback:
                self.callback()
            self.destroy()
        except Exception as exc:  # pragma: no cover
            connection.rollback()
            messagebox.showerror("Save Error", f"Unable to save settings: {exc}", parent=self)
        finally:
            connection.close()
