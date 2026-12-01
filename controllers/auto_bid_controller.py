from controllers.auction_controller import AuctionController
from domain.auto_bid import AutoBid
from domain.rule_violation import RuleViolation
from domain.role import Role
from domain.auction_status import AuctionStatus


class AutoBidController(AuctionController):
    """Направление «Автоматические ставки»: система повышает ставку покупателя на минимальный шаг
    при появлении конкурентов, пока не достигнут заданный лимит."""

    def __init__(self, auction_storage, format, notification_service, scheduler, payment_controller,
                 auto_bid_storage):
        super().__init__(auction_storage, format, notification_service, scheduler, payment_controller)
        self.auto_bids = auto_bid_storage

    def set_limit(self, auction_id: int, buyer, max_amount: float) -> None:
        try:
            auction = self.storage.find(auction_id)
            if auction is None:
                raise RuleViolation("Аукцион не найден")
            if buyer is None or buyer.role != Role.BUYER or buyer.blocked:
                raise RuleViolation("Задавать лимит могут только незаблокированные покупатели")
            if auction.status != AuctionStatus.OPEN:
                raise RuleViolation("Торги по этому лоту завершены")
            if max_amount < auction.current_price + auction.lot.bid_step:
                raise RuleViolation(
                    f"Лимит должен быть не меньше {auction.current_price + auction.lot.bid_step:g} руб.")
        except RuleViolation as error:
            for window in self.windows:
                window.show_error(str(error))
            return
        self.auto_bids.add(AutoBid(buyer, auction, max_amount))
        self._outbid_automatically(auction)

    def place_bid(self, auction_id: int, buyer, amount: float) -> None:
        super().place_bid(auction_id, buyer, amount)
        auction = self.storage.find(auction_id)
        if auction is not None:
            self._outbid_automatically(auction)

    def _outbid_automatically(self, auction) -> None:
        while True:
            auction = self.storage.find(auction.id)
            leader = auction.get_leader()
            next = auction.current_price + auction.lot.bid_step
            candidates = [a for a in self.auto_bids.find_by_auction(auction)
                         if (leader is None or a.buyer.id != leader.id) and a.max_amount >= next]
            if not candidates or not auction.check_bid(next):
                break
            selected = max(candidates, key=lambda a: a.max_amount)
            AuctionController.place_bid(self, auction.id, selected.buyer, next)
            if self.storage.find(auction.id).current_price <= auction.current_price:
                break  # ставка не принята – выходим, чтобы не зациклиться
        result = self.storage.find(auction.id)
        for window in self.windows:
            window.refresh_price(result.current_price)
