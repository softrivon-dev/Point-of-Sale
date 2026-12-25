from __future__ import annotations

import tkinter as tk
from tkinter import messagebox, ttk

from pos.services.auth_service import ROLES, change_password, create_user, list_users, set_user_active
from pos.ui.password_dialog import PasswordDialog


class UsersWindow(tk.Toplevel):
    """Administrator screen: add logins, reset passwords, block or allow users."""

    def __init__(self, parent, current_user: dict):
        super().__init__(parent)
        self.transient(parent)  # always in front of the window that opened it
        self.title("Users")
        self.geometry("560x380")
        self.current_user = current_user

        self.tree = ttk.Treeview(self, columns=("username", "role", "status"), show="headings")
        for key, text in (("username", "Username"), ("role", "Role"), ("status", "Status")):
            self.tree.heading(key, text=text)
            self.tree.column(key, width=150, anchor="w")
        self.tree.pack(fill="both", expand=True, padx=10, pady=10)

        buttons = ttk.Frame(self)
        buttons.pack(fill="x", padx=10, pady=(0, 10))
        ttk.Button(buttons, text="Add User", command=self.add_user).pack(side="left")
        ttk.Button(buttons, text="Reset Password", command=self.reset_password).pack(side="left", padx=6)
        ttk.Button(buttons, text="Block / Allow", command=self.toggle_active).pack(side="left")
        self.load_users()

    def load_users(self):
        self.users = {str(user["id"]): user for user in list_users()}
        self.tree.delete(*self.tree.get_children())
        for iid, user in self.users.items():
            self.tree.insert("", "end", iid=iid, values=(user["username"], user["role"], "Active" if user["is_active"] else "Blocked"))

    def _selected(self) -> dict | None:
        selected = self.tree.selection()
        if not selected:
            messagebox.showinfo("Choose a user", "Select a user in the list first.", parent=self)
            return None
        return self.users[selected[0]]

    def add_user(self):
        def save(username, password):
            create_user(username, password, dialog.role_var.get())
            self.load_users()

        dialog = PasswordDialog(self, "Add User", "Create a login for a member of staff.", save, ask_username=True, roles=ROLES)
        dialog.grab_set()

    def reset_password(self):
        user = self._selected()
        if user:
            PasswordDialog(
                self, "Reset Password", f"New password for {user['username']}:",
                lambda _name, password: change_password(user["id"], password),
            ).grab_set()

    def toggle_active(self):
        user = self._selected()
        if not user:
            return
        if user["id"] == self.current_user["id"]:
            messagebox.showerror("Not allowed", "You cannot block your own login.", parent=self)
            return
        set_user_active(user["id"], not user["is_active"])
        self.load_users()
