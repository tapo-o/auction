import json
import threading

from infrastructure import db
from domain.category import Category
from domain.lot import Lot
from domain.lot_status import LotStatus

_INITIAL_CATEGORIES = ["Электроника", "Одежда и обувь", "Дом и сад", "Коллекционирование",
                        "Спорт и отдых", "Автотовары"]


class LotStorage:
    def __init__(self, db_connection_string: str, user_storage):
        self.table_name = "lots"
        self._users = user_storage
        self._db = db.connect(db_connection_string)
        self._lock = threading.RLock()
        db.command(self._db, self._lock, 'CREATE TABLE IF NOT EXISTS "categories" (id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL UNIQUE)')
        db.command(self._db, self._lock, f'''CREATE TABLE IF NOT EXISTS "{self.table_name}" (
            id INTEGER PRIMARY KEY AUTOINCREMENT, seller_id INTEGER NOT NULL, category_id INTEGER NOT NULL,
            name TEXT NOT NULL, description TEXT NOT NULL, photos TEXT NOT NULL,
            start_price REAL NOT NULL, bid_step REAL NOT NULL, reserve_price REAL,
            end_time TEXT NOT NULL, status TEXT NOT NULL, moderator_comment TEXT)''')
        if not db.query(self._db, self._lock, 'SELECT 1 FROM "categories" LIMIT 1'):
            for name in _INITIAL_CATEGORIES:
                db.command(self._db, self._lock, 'INSERT INTO "categories" (name) VALUES (?)', (name,))

    def add(self, lot: Lot) -> None:
        """Добавляет новый лот (id == 0) или сохраняет изменения существующего."""
        values = (lot.seller.id, lot.category.id, lot.name, lot.description,
                    json.dumps(lot.photos, ensure_ascii=False), lot.start_price, lot.bid_step,
                    lot.reserve_price, db.to_iso(lot.end_time), lot.status.value,
                    lot.moderator_comment)
        if lot.id:
            db.command(self._db, self._lock, f'''UPDATE "{self.table_name}" SET seller_id=?, category_id=?, name=?,
                description=?, photos=?, start_price=?, bid_step=?, reserve_price=?, end_time=?,
                status=?, moderator_comment=? WHERE id=?''', values + (lot.id,))
        else:
            lot.id = db.command(self._db, self._lock, f'''INSERT INTO "{self.table_name}" (seller_id, category_id,
                name, description, photos, start_price, bid_step, reserve_price, end_time,
                status, moderator_comment) VALUES (?,?,?,?,?,?,?,?,?,?,?)''', values)

    def find(self, lot_id: int) -> Lot | None:
        row = db.query(self._db, self._lock, f'SELECT * FROM "{self.table_name}" WHERE id=?', (lot_id,))
        return self._from_row(row[0]) if row else None

    def find_by_category(self, category: Category) -> list:
        return self._list(f'WHERE category_id=? ORDER BY id DESC', (category.id,))

    def find_by_seller(self, seller) -> list:
        return self._list(f'WHERE seller_id=? ORDER BY id DESC', (seller.id,))

    def find_by_status(self, status: LotStatus) -> list:
        return self._list(f'WHERE status=? ORDER BY id', (status.value,))

    def categories(self) -> list:
        return [Category(s["id"], s["name"])
                for s in db.query(self._db, self._lock, 'SELECT * FROM "categories" ORDER BY id')]

    def _list(self, condition: str, params) -> list:
        row = db.query(self._db, self._lock, f'SELECT * FROM "{self.table_name}" {condition}', params)
        return [self._from_row(s) for s in row]

    def _from_row(self, s) -> Lot:
        category = next(k for k in self.categories() if k.id == s["category_id"])
        return Lot(s["id"], self._users.find(s["seller_id"]), category, s["name"], s["description"],
                   json.loads(s["photos"]), s["start_price"], s["bid_step"], s["reserve_price"],
                   db.from_iso(s["end_time"]), LotStatus(s["status"]), s["moderator_comment"])
