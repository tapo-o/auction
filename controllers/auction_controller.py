from domain.auction import Auction
from domain.rule_violation import RuleViolation
from domain.role import Role
from domain.lot_status import LotStatus
from domain.auction_status import AuctionStatus
from domain.bid import Bid
from domain.notification_type import NotificationType
from domain.time import now
from infrastructure.timer_handler import TimerHandler


class AuctionController(TimerHandler):
    def __init__(self, auction_storage, format, notification_service, scheduler, payment_controller):
        self.refresh_interval_sec = 5
        self.storage = auction_storage
        self.format = format
        self.service = notification_service
        self.scheduler = scheduler
        self.payment = payment_controller
        self.windows: list = []  # окна торгов, которым контроллер сообщает результат ставки

    def open_auction(self, lot) -> None:
        self._open(lot, self.format)

    def place_bid(self, auction_id: int, buyer, amount: float) -> None:
        try:
            auction = self.storage.find(auction_id)
            if auction is None:
                raise RuleViolation("Аукцион не найден")
            if buyer is None or buyer.role != Role.BUYER:
                raise RuleViolation("Делать ставки могут только покупатели")
            if buyer.blocked:
                raise RuleViolation("Учётная запись заблокирована")
            if auction.lot.status != LotStatus.PUBLISHED or not auction.check_bid(amount):
                raise RuleViolation(self._bid_error_text(auction))
        except RuleViolation as error:
            for window in self.windows:
                window.show_error(str(error))
            return
        previous_leader = auction.get_leader()
        auction.add_bid(Bid(buyer, amount, now()))
        self.storage.add(auction)
        if previous_leader is not None and previous_leader.id != buyer.id:
            self.service.notify(previous_leader, NotificationType.BID_OUTBID,
                                f"Вашу ставку по лоту «{auction.lot.name}» перебили: {auction.current_price:g} руб.")
        for window in self.windows:
            window.refresh_price(auction.current_price)

    def auction_by_lot(self, lot):
        return self.storage.find_by_lot(lot)

    def on_timer(self, id: int) -> None:
        auction = self.storage.find(id)
        if auction is None or auction.status != AuctionStatus.OPEN:
            return  # событие уже обработано
        if auction.lot.status != LotStatus.PUBLISHED:  # лот снят модератором
            auction.status = AuctionStatus.FAILED
            self.storage.add(auction)
            return
        winner = auction.close()
        self.storage.add(auction)
        if winner is not None:
            self.payment.create_payment(auction, winner)
        else:
            self.service.notify(auction.lot.seller, NotificationType.AUCTION_END,
                                f"Торги по лоту «{auction.lot.name}» завершены без ставок: торги не состоялись")

    def _open(self, lot, format) -> None:
        auction = Auction(0, lot, format, lot.start_price, lot.end_time)
        self.storage.add(auction)      # здесь появляется идентификатор аукциона
        format.on_opening(auction)
        self.storage.add(auction)
        self.scheduler.schedule(auction.end_time, self, auction.id)

    @staticmethod
    def _bid_error_text(auction) -> str:
        if auction.status != AuctionStatus.OPEN or now() >= auction.end_time:
            return "Торги по этому лоту завершены"
        minimum = auction.min_bid()
        if minimum is None:
            return "Ставка отклонена: по этому лоту ставки больше не принимаются"
        return f"Ставка меньше допустимой: минимум {minimum:g} руб."
