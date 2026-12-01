from domain.category import Category
from domain.rule_violation import RuleViolation


class CatalogWindow:
    def __init__(self, lot_controller, user_session, bidding):
        self.category_id = None
        self.lots: list = []
        self.auctions: dict = {}
        self.categories: list = []
        self.error = ""
        self.controller = lot_controller
        self.user_session = user_session
        self.bidding = bidding

    def _open(self):
        self.categories = self.controller.categories()
        self.find_lots(None)
        return self

    def find_lots(self, category: Category | None) -> None:
        self.category_id = category.id if category is not None else None
        self.show_lots(self.controller.find_lots(category))

    def open_lot(self, lot_id: int):
        """Открывает карточку лота: возвращает AuctionWindow с показанным аукционом (None, если лот недоступен)."""
        try:
            auction = self.controller.open_lot(lot_id, self.user_session.current_user)
        except RuleViolation as error:
            self.error = str(error)
            return None
        self.bidding.show_auction(auction)
        return self.bidding

    def show_lots(self, lots: list) -> None:
        self.lots = lots
        self.auctions = {lot.id: self.bidding.controller.auction_by_lot(lot) for lot in lots}
