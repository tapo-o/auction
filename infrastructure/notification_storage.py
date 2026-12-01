import threading

from infrastructure import db
from domain.notification_status import NotificationStatus
from domain.notification_type import NotificationType
from domain.notification import Notification


class NotificationStorage:
    def __init__(self, db_connection_string: str, user_storage):
        self.table_name = "notifications"
        self._users = user_storage
        self._db = db.connect(db_connection_string)
        self._lock = threading.RLock()
        db.command(self._db, self._lock, f'''CREATE TABLE IF NOT EXISTS "{self.table_name}" (
            id INTEGER PRIMARY KEY AUTOINCREMENT, recipient_id INTEGER NOT NULL, text TEXT NOT NULL,
            kind TEXT NOT NULL, status TEXT NOT NULL, send_count INTEGER NOT NULL, confirmed_at TEXT, created_at TEXT)''')
        # база, созданная старой версией, не содержит времени создания – добавляем столбец
        columns = [r["name"] for r in db.query(self._db, self._lock, f'PRAGMA table_info("{self.table_name}")')]
        if "created_at" not in columns:
            db.command(self._db, self._lock, f'ALTER TABLE "{self.table_name}" ADD COLUMN created_at TEXT')

    def add(self, notification: Notification) -> None:
        values = (notification.recipient.id, notification.text, notification.kind.value, notification.status.value,
                    notification.send_count, db.to_iso(notification.confirmed_at), db.to_iso(notification.created_at))
        if notification.id:
            db.command(self._db, self._lock, f'''UPDATE "{self.table_name}" SET recipient_id=?, text=?, kind=?, status=?,
                send_count=?, confirmed_at=?, created_at=? WHERE id=?''', values + (notification.id,))
        else:
            notification.id = db.command(self._db, self._lock, f'''INSERT INTO "{self.table_name}" (recipient_id, text,
                kind, status, send_count, confirmed_at, created_at) VALUES (?,?,?,?,?,?,?)''', values)

    def find(self, id: int) -> Notification | None:
        row = db.query(self._db, self._lock, f'SELECT * FROM "{self.table_name}" WHERE id=?', (id,))
        return self._from_row(row[0]) if row else None

    def find_by_recipient(self, recipient) -> list:
        row = db.query(self._db, self._lock,
                           f'SELECT * FROM "{self.table_name}" WHERE recipient_id=? ORDER BY id DESC', (recipient.id,))
        return [self._from_row(s) for s in row]

    def _from_row(self, s) -> Notification:
        return Notification(self._users.find(s["recipient_id"]), NotificationType(s["kind"]), s["id"],
                           NotificationStatus(s["status"]), s["send_count"], db.from_iso(s["confirmed_at"]),
                           s["text"], created_at=db.from_iso(s["created_at"]))
