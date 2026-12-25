from __future__ import annotations

import logging
import sys
import tkinter as tk
from pathlib import Path
from tkinter import messagebox

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from pos.config import settings
from pos.ui.login_window import LoginWindow
from pos.ui.main_window import MainWindow


class PosApp:
    """Application entry point which manages the Login and main POS windows."""

    def __init__(self):
        self.login_window = LoginWindow(on_success=self.on_login_success)

    def on_login_success(self, user: dict):
        self.login_window.destroy()
        main_window = MainWindow(user)
        main_window.mainloop()

    def run(self):
        self.login_window.mainloop()


def show_unexpected_error(_widget, exc_type, exc, trace) -> None:
    """Tell the user when something fails, instead of doing nothing."""

    logging.getLogger("pos").error("Unexpected error", exc_info=(exc_type, exc, trace))
    messagebox.showerror("Something went wrong", f"{exc}\n\nDetails are in {settings.log_path}")


def main() -> None:
    log_path = Path(settings.log_path)
    log_path.parent.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(filename=log_path, level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    tk.Tk.report_callback_exception = show_unexpected_error
    app = PosApp()
    app.run()


if __name__ == "__main__":
    main()
