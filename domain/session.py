import threading
import uuid
from datetime import datetime

from domain.time import now


class Session:
    """«data». Веб-приложение обслуживает нескольких пользователей, поэтому единственный объект Session,
    созданный Сборщиком, хранит записи по каждой сессии браузера; id, login_time и current_user относятся к сессии,
    идентификатор которой присвоен атрибуту id в текущем запросе."""

    def __init__(self):
        self._records: dict[str, dict] = {}
        self._current = threading.local()

    @property
    def id(self) -> str | None:
        return getattr(self._current, "id", None)

    @id.setter
    def id(self, value: str | None) -> None:
        self._current.id = value
        if value is not None:
            self._records.setdefault(value, {"user": None, "time": None})

    def close_for_user(self, user_id: int) -> None:
        """Завершает все сессии браузера, в которых вошёл пользователь с этим id (например, при блокировке)."""
        for record in self._records.values():
            if record["user"] is not None and record["user"].id == user_id:
                record["user"], record["time"] = None, None

    @property
    def login_time(self) -> datetime | None:
        record = self._records.get(self.id)
        return record["time"] if record else None

    @property
    def current_user(self):
        record = self._records.get(self.id)
        return record["user"] if record else None

    @current_user.setter
    def current_user(self, user) -> None:
        if self.id is None:
            self.id = uuid.uuid4().hex
        record = self._records[self.id]
        record["user"] = user
        record["time"] = now() if user is not None else None
