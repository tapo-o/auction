import logging
import threading
from datetime import datetime

from infrastructure import db
from infrastructure.timer_handler import TimerHandler
from domain.time import now

_log = logging.getLogger("Scheduler")


def _key(handler) -> str:
    """Имя класса, который напрямую реализует TimerHandler (подклассы направлений получают тот же ключ)."""
    for cls in type(handler).__mro__:
        if TimerHandler in cls.__bases__:
            return cls.__name__
    return type(handler).__name__


class Scheduler:
    """Фоновый поток: раз в check_interval_sec проверяет сроки и вызывает on_timer(id) обработчика.
    Сроки хранятся в базе (таблица «deadlines»), поэтому после перезапуска проверка продолжается.
    Список обработчиков (связь «handlers» планировщика) заполняет Сборщик после создания контроллеров."""

    def __init__(self, db_connection_string: str, handlers: list, lock=None,
                 start: bool = True):
        self.check_interval_sec = 60
        self.handlers = handlers
        self._lock_builder = lock or threading.RLock()
        self._db = db.connect(db_connection_string)
        self._lock = threading.RLock()
        db.command(self._db, self._lock, '''CREATE TABLE IF NOT EXISTS "deadlines" (
            id INTEGER PRIMARY KEY AUTOINCREMENT, time TEXT NOT NULL, handler TEXT NOT NULL,
            object_id INTEGER NOT NULL, done INTEGER NOT NULL DEFAULT 0)''')
        self._stop = threading.Event()
        self._thread = None
        if start:
            self._thread = threading.Thread(target=self._loop, name="Scheduler", daemon=True)
            self._thread.start()

    def schedule(self, time: datetime, handler: TimerHandler, id: int) -> None:
        db.command(self._db, self._lock, 'INSERT INTO "deadlines" (time, handler, object_id) VALUES (?,?,?)',
                   (db.to_iso(time), _key(handler), id))

    def stop(self) -> None:
        self._stop.set()

    def _loop(self) -> None:
        while not self._stop.wait(self.check_interval_sec):
            try:
                self._check()
            except Exception:  # поток не должен умирать из-за одной ошибки
                _log.exception("Ошибка при проверке сроков")

    def _check(self) -> int:
        """Одна проверка: вызывает обработчики для всех наступивших сроков. Возвращает число обработанных сроков."""
        done = 0
        with self._lock_builder:
            due = db.query(self._db, self._lock,
                                    'SELECT * FROM "deadlines" WHERE done=0 AND time<=? ORDER BY time, id',
                                    (db.to_iso(now()),))
            for deadline in due:
                handler = next((o for o in self.handlers if _key(o) == deadline["handler"]), None)
                if handler is None:
                    continue
                db.command(self._db, self._lock, 'UPDATE "deadlines" SET done=1 WHERE id=?', (deadline["id"],))
                try:
                    handler.on_timer(deadline["object_id"])
                    done += 1
                except Exception:
                    _log.exception("Ошибка обработчика %s для объекта %s", deadline["handler"], deadline["object_id"])
        return done
