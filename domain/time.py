"""Время по часам сервера. Единственное место получения текущего времени (удобно подменять в тестах)."""
from datetime import datetime


def now() -> datetime:
    return datetime.now()
