from __future__ import annotations

import logging
from typing import Any, Optional

from mysql.connector import Error
from mysql.connector.pooling import MySQLConnectionPool

from pos.config import settings

logger = logging.getLogger(__name__)

_pool: Optional[MySQLConnectionPool] = None


def get_pool() -> MySQLConnectionPool:
    """Create and cache the MySQL connection pool."""

    global _pool
    if _pool is None:
        _pool = MySQLConnectionPool(
            pool_name="pos_pool",
            pool_size=10,
            **settings.mysql_config,
        )
    return _pool


def get_db_connection():
    """Get a managed database connection from the pool."""

    try:
        return get_pool().get_connection()
    except Error as exc:  # pragma: no cover - runtime failure path
        logger.exception("Failed to establish a MySQL connection: %s", exc)
        raise


def execute_script(sql: str) -> None:
    """Run a SQL script for setup, migration, or seed operations."""

    connection = get_db_connection()
    try:
        cursor = connection.cursor()
        cursor.execute(sql, multi=True)
        connection.commit()
    finally:
        if connection.is_connected():
            connection.close()
