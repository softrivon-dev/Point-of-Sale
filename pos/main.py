from __future__ import annotations

import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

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


def main() -> None:
    app = PosApp()
    app.run()


if __name__ == "__main__":
    main()
