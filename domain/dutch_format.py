from datetime import timedelta

from infrastructure.timer_handler import TimerHandler
from domain.auction_status import AuctionStatus
from domain.auction_format import AuctionFormat
from domain.time import now


class DutchFormat(AuctionFormat, TimerHandler):
    """Цена стартует со стартовой цены лота и каждые decrease_interval минут снижается на decrease_step,
    но не ниже min_price (и не ниже резервной цены лота). Побеждает первый покупатель, согласившийся на текущую цену.
    Атрибут bidding (контроллер, закрывающий аукцион) присваивает Сборщик."""

    def __init__(self, auction_storage, scheduler, decrease_step: float = 10, min_price: float = 1,
                 decrease_interval: float = 10):
        self._name = "dutch"
        self.decrease_step = decrease_step
        self.min_price = min_price
        self.decrease_interval = decrease_interval  # минуты
        self.auctions = auction_storage
        self.scheduler = scheduler
        self.bidding = None

    def name(self) -> str:
        return self._name

    def on_opening(self, auction) -> None:
        auction.current_price = auction.lot.start_price
        self._schedule(auction)

    def check_bid(self, auction, amount: float) -> bool:
        return not auction.bids and amount == auction.current_price

    def determine_winner(self, auction):
        return auction.get_leader() if auction.bids else None

    def on_timer(self, id: int) -> None:
        auction = self.auctions.find(id)
        if auction is None or auction.status != AuctionStatus.OPEN:
            return
        if auction.bids:      # первая ставка сделана – торги закрываются
            self.bidding.on_timer(id)
            return
        lower = max(self.min_price, auction.lot.reserve_price or 0)
        new = max(lower, auction.current_price - self.decrease_step)
        if new < auction.current_price:
            auction.current_price = new
            self.auctions.add(auction)
        self._schedule(auction)

    def _schedule(self, auction) -> None:
        next = now() + timedelta(minutes=self.decrease_interval)
        if next < auction.end_time:
            self.scheduler.schedule(next, self, auction.id)
