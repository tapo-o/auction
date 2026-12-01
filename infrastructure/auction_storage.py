import threading

from infrastructure import db
from domain.auction import Auction
from domain.auction_status import AuctionStatus
from domain.bid import Bid


class AuctionStorage:
    """Ставки аукциона хранятся в таблице «bids». Форматы восстанавливаются по названию из словаря форматов,
    который заполняет Сборщик (словарь передаётся в конструктор)."""

    def __init__(self, db_connection_string: str, lot_storage, user_storage, formats: dict):
        self.table_name = "auctions"
        self._lots = lot_storage
        self._users = user_storage
        self._formats = formats
        self._db = db.connect(db_connection_string)
        self._lock = threading.RLock()
        db.command(self._db, self._lock, f'''CREATE TABLE IF NOT EXISTS "{self.table_name}" (
            id INTEGER PRIMARY KEY AUTOINCREMENT, lot_id INTEGER NOT NULL, format TEXT NOT NULL,
            current_price REAL NOT NULL, end_time TEXT NOT NULL, status TEXT NOT NULL)''')
        db.command(self._db, self._lock, '''CREATE TABLE IF NOT EXISTS "bids" (
            id INTEGER PRIMARY KEY AUTOINCREMENT, auction_id INTEGER NOT NULL, buyer_id INTEGER NOT NULL,
            amount REAL NOT NULL, time TEXT NOT NULL)''')

    def add(self, auction: Auction) -> None:
        """Добавляет новый аукцион (id == 0) или сохраняет изменения существующего вместе со ставками."""
        values = (auction.lot.id, auction.format.name(), auction.current_price,
                    db.to_iso(auction.end_time), auction.status.value)
        with self._lock:
            if auction.id:
                self._db.execute(f'''UPDATE "{self.table_name}" SET lot_id=?, format=?, current_price=?,
                    end_time=?, status=? WHERE id=?''', values + (auction.id,))
            else:
                auction.id = self._db.execute(f'''INSERT INTO "{self.table_name}" (lot_id, format, current_price,
                    end_time, status) VALUES (?,?,?,?,?)''', values).lastrowid
            self._db.execute('DELETE FROM "bids" WHERE auction_id=?', (auction.id,))
            for bid in auction.bids:
                self._db.execute('INSERT INTO "bids" (auction_id, buyer_id, amount, time) VALUES (?,?,?,?)',
                                 (auction.id, bid.buyer.id, bid.amount, db.to_iso(bid.time)))
            self._db.commit()

    def find(self, auction_id: int) -> Auction | None:
        row = db.query(self._db, self._lock, f'SELECT * FROM "{self.table_name}" WHERE id=?', (auction_id,))
        return self._from_row(row[0]) if row else None

    def find_by_lot(self, lot) -> Auction | None:
        row = db.query(self._db, self._lock,
                           f'SELECT * FROM "{self.table_name}" WHERE lot_id=? ORDER BY id DESC LIMIT 1', (lot.id,))
        return self._from_row(row[0]) if row else None

    def find_open(self) -> list:
        row = db.query(self._db, self._lock,
                           f'SELECT * FROM "{self.table_name}" WHERE status=? ORDER BY end_time',
                           (AuctionStatus.OPEN.value,))
        return [self._from_row(s) for s in row]

    def _from_row(self, s) -> Auction:
        bids = [Bid(self._users.find(t["buyer_id"]), t["amount"], db.from_iso(t["time"]))
                  for t in db.query(self._db, self._lock,
                                     'SELECT * FROM "bids" WHERE auction_id=? ORDER BY id', (s["id"],))]
        return Auction(s["id"], self._lots.find(s["lot_id"]), self._formats[s["format"]], s["current_price"],
                       db.from_iso(s["end_time"]), AuctionStatus(s["status"]), bids)
