from __future__ import annotations

import tkinter as tk
from tkinter import messagebox, ttk

from pos.services.auth_service import authenticate_user


class LoginWindow(tk.Tk):
    """Login screen for the POS application."""

    def __init__(self, on_success=None):
        super().__init__()
        self.title("POS Login")
        self.geometry("420x260")
        self.resizable(False, False)
        self.on_success = on_success

        self.configure(bg="#f3f4f6")

        title = ttk.Label(self, text="Restaurant POS", font=("Segoe UI", 18, "bold"))
        title.pack(pady=(16, 10))

        form = ttk.Frame(self, padding=18)
        form.pack(fill="both", expand=True)

        ttk.Label(form, text="Username").grid(row=0, column=0, sticky="w", pady=6)
        self.username_var = tk.StringVar()
        username_entry = ttk.Entry(form, textvariable=self.username_var, width=28)
        username_entry.grid(row=0, column=1, sticky="ew", padx=(10, 0))

        ttk.Label(form, text="Password").grid(row=1, column=0, sticky="w", pady=6)
        self.password_var = tk.StringVar()
        password_entry = ttk.Entry(form, textvariable=self.password_var, width=28, show="*")
        password_entry.grid(row=1, column=1, sticky="ew", padx=(10, 0))

        login_btn = ttk.Button(form, text="Login", command=self.handle_login)
        login_btn.grid(row=2, column=1, sticky="e", pady=(18, 0))

        self.bind("<Return>", lambda event: self.handle_login())
        username_entry.focus_set()

    def handle_login(self):
        username = self.username_var.get().strip()
        password = self.password_var.get()
        if not username or not password:
            messagebox.showerror("Input required", "Please enter both username and password.")
            return

        user = authenticate_user(username, password)
        if user is None:
            messagebox.showerror("Login failed", "Invalid username/password or inactive account.")
            return

        if self.on_success:
            self.on_success(user)
        else:
            self.destroy()
