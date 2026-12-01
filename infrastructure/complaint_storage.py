import threading

from infrastructure import db
from domain.complaint import Complaint
from domain.complaint_status import ComplaintStatus


class ComplaintStorage:
    def __init__(self, db_connection_string: str, payment_storage, user_storage):
        self.table_name = "complaints"
        self._payments = payment_storage
        self._users = user_storage
        self._db = db.connect(db_connection_string)
        self._lock = threading.RLock()
        db.command(self._db, self._lock, f'''CREATE TABLE IF NOT EXISTS "{self.table_name}" (
            id INTEGER PRIMARY KEY AUTOINCREMENT, author_id INTEGER NOT NULL, payment_id INTEGER NOT NULL,
            text TEXT NOT NULL, status TEXT NOT NULL, decision TEXT)''')

    def add(self, complaint: Complaint) -> None:
        values = (complaint.author.id, complaint.payment.id, complaint.text, complaint.status.value, complaint.decision)
        if complaint.id:
            db.command(self._db, self._lock, f'''UPDATE "{self.table_name}" SET author_id=?, payment_id=?, text=?,
                status=?, decision=? WHERE id=?''', values + (complaint.id,))
        else:
            complaint.id = db.command(self._db, self._lock, f'''INSERT INTO "{self.table_name}" (author_id, payment_id,
                text, status, decision) VALUES (?,?,?,?,?)''', values)

    def find(self, complaint_id: int) -> Complaint | None:
        row = db.query(self._db, self._lock, f'SELECT * FROM "{self.table_name}" WHERE id=?', (complaint_id,))
        return self._from_row(row[0]) if row else None

    def find_by_payment(self, payment) -> list:
        row = db.query(self._db, self._lock,
                       f'SELECT * FROM "{self.table_name}" WHERE payment_id=? ORDER BY id DESC', (payment.id,))
        return [self._from_row(s) for s in row]

    def find_unreviewed(self) -> list:
        row = db.query(self._db, self._lock, f'SELECT * FROM "{self.table_name}" WHERE status=? ORDER BY id',
                           (ComplaintStatus.UNDER_REVIEW.value,))
        return [self._from_row(s) for s in row]

    def _from_row(self, s) -> Complaint:
        return Complaint(s["id"], self._users.find(s["author_id"]), self._payments.find(s["payment_id"]),
                      s["text"], ComplaintStatus(s["status"]), s["decision"])
