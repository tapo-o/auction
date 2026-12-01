import threading

from infrastructure import db
from domain.auto_bid import AutoBid


class AutoBidStorage:
    def __init__(self, db_connection_string: str, auction_storage, user_storage):
        self.table_name = "auto_bids"
        self._auctions = auction_storage
        self._users = user_storage
        self._db = db.connect(db_connection_string)
        self._lock = threading.RLock()
        db.command(self._db, self._lock, f'''CREATE TABLE IF NOT EXISTS "{self.table_name}" (
            id INTEGER PRIMARY KEY AUTOINCREMENT, auction_id INTEGER NOT NULL, buyer_id INTEGER NOT NULL,
            max_amount REAL NOT NULL, UNIQUE (auction_id, buyer_id))''')

    def add(self, auto_bid: AutoBid) -> None:
        """Один покупатель – один лимит на аукцион: повторное добавление заменяет лимит."""
        db.command(self._db, self._lock, f'''INSERT INTO "{self.table_name}" (auction_id, buyer_id, max_amount)
            VALUES (?,?,?) ON CONFLICT (auction_id, buyer_id) DO UPDATE SET max_amount=excluded.max_amount''',
                   (auto_bid.auction.id, auto_bid.buyer.id, auto_bid.max_amount))

    def find_by_auction(self, auction) -> list:
        row = db.query(self._db, self._lock,
                           f'SELECT * FROM "{self.table_name}" WHERE auction_id=? ORDER BY id', (auction.id,))
        return [AutoBid(self._users.find(s["buyer_id"]), auction, s["max_amount"]) for s in row]
