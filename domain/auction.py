from datetime import datetime

from domain.rule_violation import RuleViolation
from domain.auction_status import AuctionStatus
from domain.time import now


class Auction:
    """Связи: лот (Lot), формат (AuctionFormat, 1), ставки (Bid, 0..*)."""

    def __init__(self, id: int, lot, format, current_price: float, end_time: datetime,
                 status: AuctionStatus = AuctionStatus.OPEN, bids: list | None = None):
        self.id = id
        self.lot = lot
        self.format = format
        self.current_price = current_price
        self.end_time = end_time
        self.status = status
        self.bids = bids if bids is not None else []

    def check_bid(self, amount: float) -> bool:
        """Ставки принимаются, пока аукцион открыт и не наступило время окончания; сумму проверяет формат."""
        if self.status != AuctionStatus.OPEN or now() >= self.end_time:
            return False
        return self.format.check_bid(self, amount)

    def get_leader(self):
        if not self.bids:
            return None
        return max(self.bids, key=lambda s: s.amount).buyer

    def add_bid(self, bid) -> None:
        self.bids.append(bid)
        self.current_price = bid.amount

    def close(self):
        """Определяет победителя по правилам формата и возвращает его (None, если ставок не было)."""
        if self.status != AuctionStatus.OPEN:
            raise RuleViolation("Аукцион уже закрыт")
        winner = self.format.determine_winner(self)
        self.status = AuctionStatus.FINISHED if winner is not None else AuctionStatus.FAILED
        return winner

    def min_bid(self) -> float | None:
        """Наименьшая сумма, которую принимает формат (для подсказки в окне и текста ошибки)."""
        for candidate in (self.current_price, self.current_price + self.lot.bid_step):
            if self.format.check_bid(self, candidate):
                return candidate
        return None
