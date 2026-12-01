from ui.auction_window import AuctionWindow


class AutoBidWindow(AuctionWindow):
    """Направление «Автоматические ставки»: в окно торгов добавлен блок «Автоставка»."""

    def __init__(self, auto_bid_controller, user_session):
        super().__init__(auto_bid_controller, user_session)
        self.max_amount = 0.0

    def set_limit(self, max_amount: float) -> None:
        self.max_amount = max_amount
        self.controller.set_limit(self.auction_id, self.user_session.current_user, max_amount)
