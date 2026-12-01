"""Небольшие функции работы с SQLite, общие для хранилищ (классом не являются)."""
import sqlite3
from datetime import datetime


def connect(string_connection: str) -> sqlite3.Connection:
    connection = sqlite3.connect(string_connection, check_same_thread=False, timeout=30)
    connection.row_factory = sqlite3.Row
    try:
        connection.execute("PRAGMA journal_mode=WAL")
    except sqlite3.DatabaseError:
        pass
    return connection


def to_iso(time: datetime | None) -> str | None:
    return time.isoformat() if time is not None else None


def from_iso(text: str | None) -> datetime | None:
    return datetime.fromisoformat(text) if text else None


def query(connection, lock, sql: str, params=()) -> list:
    with lock:
        return connection.execute(sql, params).fetchall()


def command(connection, lock, sql: str, params=()) -> int:
    with lock:
        cursor = connection.execute(sql, params)
        connection.commit()
        return cursor.lastrowid
