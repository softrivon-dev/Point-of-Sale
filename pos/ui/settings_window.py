from __future__ import annotations

import tkinter as tk
from tkinter import messagebox, ttk

from pos.database.connection import get_db_connection


class SettingsWindow(tk.Toplevel):
    """Company settings form."""

    def __init__(self, parent):
        super().__init__(parent)
        self.title("Company Settings")
        self.geometry("560x520")
        self.parent = parent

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
                value.insert(0, settings.get(key, ""))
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
                    payload.get("address"),
                    payload.get("phone"),
                    payload.get("email"),
                    payload.get("tax_number"),
                    payload.get("currency") or "PKR",
                    payload.get("website"),
                    payload.get("footer_message") or "Thank you",
                ),
            )
            connection.commit()
            messagebox.showinfo("Saved", "Company settings saved successfully.")
            self.destroy()
        except Exception as exc:  # pragma: no cover
            connection.rollback()
            messagebox.showerror("Save Error", f"Unable to save settings: {exc}")
        finally:
            connection.close()
