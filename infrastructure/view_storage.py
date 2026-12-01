import threading

from infrastructure import db
from domain.lot_view import LotView


class ViewStorage:
    def __init__(self, db_connection_string: str, lot_storage, user_storage):
        self.table_name = "views"
        self._lots = lot_storage
        self._users = user_storage
        self._db = db.connect(db_connection_string)
        self._lock = threading.RLock()
        db.command(self._db, self._lock, f'''CREATE TABLE IF NOT EXISTS "{self.table_name}" (
            id INTEGER PRIMARY KEY AUTOINCREMENT, id_user INTEGER NOT NULL, lot_id INTEGER NOT NULL,
            time TEXT NOT NULL)''')

    def add(self, view: LotView, history_depth: int | None = None) -> None:
        """Сохраняет просмотр; если задана глубина истории, старые просмотры пользователя сверх неё удаляются."""
        db.command(self._db, self._lock, f'INSERT INTO "{self.table_name}" (id_user, lot_id, time) VALUES (?,?,?)',
                   (view.user.id, view.lot.id, db.to_iso(view.time)))
        if history_depth:
            db.command(self._db, self._lock, f'''DELETE FROM "{self.table_name}" WHERE id_user=? AND id NOT IN
                (SELECT id FROM "{self.table_name}" WHERE id_user=? ORDER BY id DESC LIMIT ?)''',
                       (view.user.id, view.user.id, history_depth))

    def find_by_user(self, user) -> list:
        row = db.query(self._db, self._lock,
                           f'SELECT * FROM "{self.table_name}" WHERE id_user=? ORDER BY id DESC', (user.id,))
        return [LotView(user, self._lots.find(s["lot_id"]), db.from_iso(s["time"])) for s in row]
