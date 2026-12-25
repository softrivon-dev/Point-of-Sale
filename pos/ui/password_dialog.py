from __future__ import annotations

import tkinter as tk
from tkinter import messagebox, ttk


class PasswordDialog(tk.Toplevel):
    """Ask for a username (optional) and a new password typed twice.

    on_save(username, password) does the saving; a ValueError from it is shown
    to the user and the window stays open. `saved` is True after success.
    """

    def __init__(self, parent, title: str, message: str, on_save, ask_username: bool = False, roles=()):
        super().__init__(parent)
        self.transient(parent)  # always in front of the window that opened it
        self.title(title)
        self.resizable(False, False)
        self.on_save = on_save
        self.saved = False

        form = ttk.Frame(self, padding=18)
        form.pack(fill="both", expand=True)
        ttk.Label(form, text=message, wraplength=340).grid(row=0, column=0, columnspan=2, sticky="w", pady=(0, 10))

        self.username_var = tk.StringVar()
        self.password_var = tk.StringVar()
        self.repeat_var = tk.StringVar()
        self.role_var = tk.StringVar(value=roles[-1] if roles else "")
        row = 1
        entries = []
        for label, variable, hidden, wanted in (
            ("Username", self.username_var, "", ask_username),
            ("New password", self.password_var, "*", True),
            ("Repeat password", self.repeat_var, "*", True),
        ):
            if not wanted:
                continue
            ttk.Label(form, text=label).grid(row=row, column=0, sticky="w", pady=6)
            entry = ttk.Entry(form, textvariable=variable, width=30, show=hidden)
            entry.grid(row=row, column=1, sticky="ew", padx=(10, 0))
            entries.append(entry)
            row += 1
        if roles:
            ttk.Label(form, text="Role").grid(row=row, column=0, sticky="w", pady=6)
            ttk.Combobox(form, textvariable=self.role_var, values=list(roles), state="readonly", width=28).grid(
                row=row, column=1, sticky="ew", padx=(10, 0)
            )
            row += 1
        ttk.Button(form, text="Save", command=self.save).grid(row=row, column=1, sticky="e", pady=(14, 0))
        self.bind("<Return>", lambda event: self.save())
        entries[0].focus_set()

    def save(self):
        if self.password_var.get() != self.repeat_var.get():
            messagebox.showerror("Check the password", "The two passwords are not the same.", parent=self)
            return
        try:
            self.on_save(self.username_var.get().strip(), self.password_var.get())
        except ValueError as exc:
            messagebox.showerror("Not saved", str(exc), parent=self)
            return
        self.saved = True
        self.destroy()
