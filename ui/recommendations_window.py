from domain.rule_violation import RuleViolation
from domain.role import Role
from ui.access_denied import AccessDenied


class RecommendationsWindow:
    """Направление «Система рекомендаций»: подборки «Рекомендуем» и «Заканчивается скоро»."""

    def __init__(self, recommendation_service, lot_controller, auction_window, user_session):
        self.open_selection = "recommended"
        self.recommended: list = []
        self.ending_soon: list = []
        self.auctions: dict = {}
        self.error = ""
        self.service = recommendation_service
        self.lot_controller = lot_controller
        self.bidding = auction_window
        self.user_session = user_session

    def _open(self):
        user = self.user_session.current_user
        if user is None or user.role != Role.BUYER:
            raise AccessDenied("Окно доступно только покупателю")
        self.show_selections(self.service.recommend(user), self.service.ending_soon())
        return self

    def show_selections(self, recommended: list, ending_soon: list) -> None:
        self.recommended = recommended
        self.ending_soon = ending_soon
        self.auctions = {l.id: self.bidding.controller.auction_by_lot(l) for l in recommended}

    def open_lot(self, lot_id: int):
        try:
            auction = self.lot_controller.open_lot(lot_id, self.user_session.current_user)
        except RuleViolation as error:
            self.error = str(error)
            return None
        self.bidding.show_auction(auction)
        return self.bidding
