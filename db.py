"""MySQL database connection and query helpers."""

from contextlib import contextmanager
from decimal import Decimal
from datetime import date, datetime
import mysql.connector
from mysql.connector import Error as MySQLError
from flask import current_app


def get_db_connection(include_database=True):
    """Create and return a new MySQL connection using current Flask config."""
    cfg = current_app.config
    params = {
        "host": cfg["DB_HOST"],
        "port": int(cfg["DB_PORT"]),
        "user": cfg["DB_USER"],
        "password": cfg["DB_PASSWORD"],
        "charset": "utf8mb4",
        "autocommit": False,
    }
    if include_database:
        params["database"] = cfg["DB_NAME"]
    return mysql.connector.connect(**params)


@contextmanager
def db_cursor(dictionary=True, commit=False):
    """Context manager yielding a MySQL cursor and ensuring clean close/rollback."""
    conn = get_db_connection(include_database=True)
    cursor = conn.cursor(dictionary=dictionary)
    try:
        yield cursor
        if commit:
            conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        cursor.close()
        conn.close()


def serialize_row(row):
    """Convert MySQL Decimal and date/datetime values into JSON-safe types."""
    if row is None:
        return None
    cleaned = {}
    for key, value in row.items():
        if isinstance(value, Decimal):
            cleaned[key] = float(value)
        elif isinstance(value, (date, datetime)):
            cleaned[key] = value.isoformat()
        else:
            cleaned[key] = value
    return cleaned


def query_all(sql, params=None):
    """Execute a SELECT query and return a list of serialized dicts."""
    with db_cursor(dictionary=True, commit=False) as cursor:
        cursor.execute(sql, params or ())
        rows = cursor.fetchall()
        return [serialize_row(row) for row in rows]


def query_one(sql, params=None):
    """Execute a SELECT query and return one serialized dict or None."""
    with db_cursor(dictionary=True, commit=False) as cursor:
        cursor.execute(sql, params or ())
        row = cursor.fetchone()
        return serialize_row(row)


def execute_write(sql, params=None):
    """Execute an INSERT, UPDATE, or DELETE query and return (lastrowid, rowcount)."""
    with db_cursor(dictionary=True, commit=True) as cursor:
        cursor.execute(sql, params or ())
        return cursor.lastrowid, cursor.rowcount


def check_db_health():
    """Verify database connectivity by running SELECT 1."""
    with db_cursor(dictionary=False, commit=False) as cursor:
        cursor.execute("SELECT 1")
        cursor.fetchone()
    return True


__all__ = [
    "MySQLError",
    "get_db_connection",
    "db_cursor",
    "serialize_row",
    "query_all",
    "query_one",
    "execute_write",
    "check_db_health",
]
