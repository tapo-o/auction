import threading

from infrastructure import db
from domain.payment import Payment
from domain.payment_status import PaymentStatus


class PaymentStorage:
    def __init__(self, db_connection_string: str, auction_storage, user_storage):
        self.table_name = "payments"
        self._auctions = auction_storage
        self._users = user_storage
        self._db = db.connect(db_connection_string)
        self._lock = threading.RLock()
        db.command(self._db, self._lock, f'''CREATE TABLE IF NOT EXISTS "{self.table_name}" (
            id INTEGER PRIMARY KEY AUTOINCREMENT, auction_id INTEGER NOT NULL, buyer_id INTEGER NOT NULL,
            amount REAL NOT NULL, fee REAL NOT NULL, payment_deadline TEXT NOT NULL, status TEXT NOT NULL)''')

    def add(self, payment: Payment) -> None:
        values = (payment.auction.id, payment.buyer.id, payment.amount, payment.fee,
                    db.to_iso(payment.payment_deadline), payment.status.value)
        if payment.id:
            db.command(self._db, self._lock, f'''UPDATE "{self.table_name}" SET auction_id=?, buyer_id=?, amount=?,
                fee=?, payment_deadline=?, status=? WHERE id=?''', values + (payment.id,))
        else:
            payment.id = db.command(self._db, self._lock, f'''INSERT INTO "{self.table_name}" (auction_id, buyer_id,
                amount, fee, payment_deadline, status) VALUES (?,?,?,?,?,?)''', values)

    def find(self, payment_id: int) -> Payment | None:
        row = db.query(self._db, self._lock, f'SELECT * FROM "{self.table_name}" WHERE id=?', (payment_id,))
        return self._from_row(row[0]) if row else None

    def find_by_buyer(self, buyer) -> list:
        row = db.query(self._db, self._lock,
                           f'SELECT * FROM "{self.table_name}" WHERE buyer_id=? ORDER BY id DESC', (buyer.id,))
        return [self._from_row(s) for s in row]

    def _from_row(self, s) -> Payment:
        return Payment(s["id"], self._auctions.find(s["auction_id"]), self._users.find(s["buyer_id"]),
                      s["amount"], s["fee"], db.from_iso(s["payment_deadline"]), PaymentStatus(s["status"]))
