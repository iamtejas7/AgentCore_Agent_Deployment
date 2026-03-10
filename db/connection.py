"""
db/connection.py — SQLite connection (no installation required)
Database file is created automatically at: ./acmeco.db
"""

import sqlite3
import os
import logging
from contextlib import contextmanager

logger = logging.getLogger(__name__)

def _get_db_path():
    if os.path.isdir("/var/task"):
        return "/tmp/acmeco.db"
    return os.path.join(os.path.dirname(os.path.dirname(__file__)), "acmeco.db")

DB_PATH = _get_db_path()
logger.info("DB_PATH resolved to: %s", DB_PATH)


def dict_factory(cursor, row):
    """Return rows as dicts instead of tuples."""
    return {col[0]: val for col, val in zip(cursor.description, row)}


@contextmanager
def get_db():
    """Context manager that yields a SQLite cursor and auto-closes."""
    logger.info("Connecting to DB at: %s (exists=%s)", DB_PATH, os.path.exists(DB_PATH))
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = dict_factory
    conn.execute("PRAGMA foreign_keys=ON")
    try:
        cursor = conn.cursor()
        yield cursor
        conn.commit()
    except Exception as e:
        logger.error("DB operation failed: %s", e, exc_info=True)
        conn.rollback()
        raise
    finally:
        conn.close()