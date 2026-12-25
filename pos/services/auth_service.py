from __future__ import annotations

import logging
from typing import Any, Optional

import bcrypt

from pos.database.connection import get_db_connection

logger = logging.getLogger(__name__)

ROLES = ("admin", "manager", "cashier")
MIN_PASSWORD_LENGTH = 8
# The password older versions shipped with. It is public, so it must be changed at login.
OLD_DEFAULT_PASSWORD = "admin123"


def validate_password(password: str) -> None:
    """Raise ValueError when a new password is not acceptable."""

    if len(password) < MIN_PASSWORD_LENGTH:
        raise ValueError(f"The password must be at least {MIN_PASSWORD_LENGTH} characters.")
    if len(password.encode("utf-8")) > 72:
        raise ValueError("The password is too long.")
    if password == OLD_DEFAULT_PASSWORD:
        raise ValueError("That password is public. Choose a different one.")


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
            "must_change_password": password == OLD_DEFAULT_PASSWORD,
        }
    finally:
        connection.close()


def change_password(user_id: int, new_password: str) -> str:
    """Update the password hash for a user."""

    validate_password(new_password)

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


def has_users() -> bool:
    """Return True when at least one user exists."""

    connection = get_db_connection()
    try:
        cursor = connection.cursor()
        cursor.execute("SELECT EXISTS(SELECT 1 FROM users)")
        return bool(cursor.fetchone()[0])
    finally:
        connection.close()


def list_users() -> list[dict[str, Any]]:
    """Return every user, without password hashes."""

    connection = get_db_connection()
    try:
        cursor = connection.cursor(dictionary=True)
        cursor.execute("SELECT id, username, role, is_active FROM users ORDER BY username ASC")
        return cursor.fetchall()
    finally:
        connection.close()


def create_user(username: str, password: str, role: str) -> int:
    """Create a login and return its id."""

    username = username.strip()
    if not username or len(username) > 50:
        raise ValueError("Enter a username of up to 50 characters.")
    if role not in ROLES:
        raise ValueError("Choose a valid role.")
    validate_password(password)

    connection = get_db_connection()
    try:
        cursor = connection.cursor()
        cursor.execute("SELECT 1 FROM users WHERE username = %s", (username,))
        if cursor.fetchone():
            raise ValueError("That username is already used.")
        cursor.execute(
            "INSERT INTO users (username, password_hash, role) VALUES (%s, %s, %s)",
            (username, hash_password(password), role),
        )
        connection.commit()
        return cursor.lastrowid
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def set_user_active(user_id: int, is_active: bool) -> None:
    """Allow or block a user's login. Sales history is kept."""

    connection = get_db_connection()
    try:
        cursor = connection.cursor()
        cursor.execute("UPDATE users SET is_active = %s WHERE id = %s", (int(is_active), user_id))
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()
