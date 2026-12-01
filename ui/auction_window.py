from datetime import datetime


class AuctionWindow:
    """Карточка лота и ставка. Страница обновляет цену каждые controller.refresh_interval_sec секунд."""

    def __init__(self, auction_controller, user_session):
        self.auction_id = 0
        self.current_price = 0.0
        self.end_time: datetime | None = None
        self.auction = None
        self.participants: dict = {}
        self.error = ""
        self.controller = auction_controller
        self.user_session = user_session
        self._opened: dict = {}   # (ид сессии, ид лота) -> Auction: у каждого пользователя своя открытая карточка
        self.controller.windows.append(self)

    def show_auction(self, auction) -> None:
        self.auction = auction
        self.auction_id = auction.id
        self.current_price = auction.current_price
        self.end_time = auction.end_time
        self.participants = {}
        for bid in auction.bids:      # «участник N» – по порядку появления в торгах
            self.participants.setdefault(bid.buyer.id, len(self.participants) + 1)
        self._opened[(self.user_session.id, auction.lot.id)] = auction

    def enter_bid(self, amount: float) -> None:
        self.controller.place_bid(self.auction_id, self.user_session.current_user, amount)

    def refresh_price(self, current_price: float) -> None:
        self.current_price = current_price

    def show_error(self, text: str) -> None:
        self.error = text

    def _restore(self, lot_id: int) -> bool:
        """Возвращает окну аукцион, открытый в этой сессии браузера (окно общее для всех пользователей)."""
        auction = self._opened.get((self.user_session.id, lot_id))
        if auction is None:
            return False
        self.show_auction(auction)
        return True

    def _refresh(self) -> None:
        fresh = self.controller.auction_by_lot(self.auction.lot)
        self.show_auction(fresh)
        self.refresh_price(fresh.current_price)
