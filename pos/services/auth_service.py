from __future__ import annotations

import logging
from typing import Any, Optional

import bcrypt

from pos.database.connection import get_db_connection

logger = logging.getLogger(__name__)


def hash_password(password: str) -> str:
    """Hash a plain-text password with bcrypt."""

    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def verify_password(password: str, password_hash: str) -> bool:
    """Return True when the supplied password matches the stored hash."""

    return bcrypt.checkpw(password.encode("utf-8"), password_hash.encode("utf-8"))


def authenticate_user(username: str, password: str) -> Optional[dict[str, Any]]:
    """Authenticate a user by username and password."""

    connection = get_db_connection()
    try:
        cursor = connection.cursor(dictionary=True)
        cursor.execute(
            "SELECT id, username, password_hash, role, is_active FROM users WHERE username = %s LIMIT 1",
            (username,),
        )
        user = cursor.fetchone()
        if user is None or not user["is_active"]:
            return None
        if not verify_password(password, user["password_hash"]):
            return None
        return {
            "id": user["id"],
            "username": user["username"],
            "role": user["role"],
        }
    finally:
        connection.close()


def change_password(user_id: int, new_password: str) -> str:
    """Update the password hash for a user."""

    connection = get_db_connection()
    try:
        cursor = connection.cursor()
        cursor.execute(
            "UPDATE users SET password_hash = %s WHERE id = %s",
            (hash_password(new_password), user_id),
        )
        connection.commit()
        return "Password updated successfully."
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def get_user_by_id(user_id: int) -> Optional[dict[str, Any]]:
    """Fetch a single user record by id."""

    connection = get_db_connection()
    try:
        cursor = connection.cursor(dictionary=True)
        cursor.execute(
            "SELECT id, username, role, is_active, created_at FROM users WHERE id = %s LIMIT 1",
            (user_id,),
        )
        return cursor.fetchone()
    finally:
        connection.close()
