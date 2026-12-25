from __future__ import annotations

import os
import sys
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv, set_key

# The packaged .exe unpacks itself to a temporary folder, so .env, logs and slips
# belong next to the .exe instead.
if getattr(sys, "frozen", False):
    BASE_DIR = Path(sys.executable).resolve().parent
else:
    BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")


@dataclass(frozen=True)
class Settings:
    """Application configuration loaded from environment variables."""

    db_host: str = os.getenv("DB_HOST", "localhost")
    db_port: int = int(os.getenv("DB_PORT", "3306"))
    db_user: str = os.getenv("DB_USER", "root")
    db_password: str = os.getenv("DB_PASSWORD", "")
    db_name: str = os.getenv("DB_NAME", "pos_db")
    log_path: str = os.getenv("APP_LOG_PATH", str(BASE_DIR / "logs" / "pos_app.log"))
    export_dir: str = os.getenv("EXPORT_DIR", str(BASE_DIR / "exports"))
    # Credit line at the bottom of customer slips. Leave empty to hide it.
    powered_by: str = os.getenv("POWERED_BY", "Softrivon")

    @property
    def mysql_config(self) -> dict:
        return {
            "host": self.db_host,
            "port": self.db_port,
            "user": self.db_user,
            "password": self.db_password,
            "database": self.db_name,
            "autocommit": False,
            "charset": "utf8mb4",
        }


settings = Settings()


def get_printers() -> tuple[str, str]:
    """Receipt and kitchen printer names for this computer (empty = not set)."""

    receipt = os.getenv("RECEIPT_PRINTER", "").strip()
    return receipt, os.getenv("KITCHEN_PRINTER", "").strip() or receipt


def save_printers(receipt: str, kitchen: str) -> None:
    """Remember this computer's printers in its .env file."""

    env_file = BASE_DIR / ".env"
    env_file.touch(exist_ok=True)
    for key, value in (("RECEIPT_PRINTER", receipt), ("KITCHEN_PRINTER", kitchen)):
        set_key(str(env_file), key, value)
        os.environ[key] = value
