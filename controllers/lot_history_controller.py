from controllers.lot_controller import LotController
from domain.lot_view import LotView
from domain.role import Role
from domain.time import now


class LotHistoryController(LotController):
    """Направление «Система рекомендаций»: запоминает, какие лоты просматривали покупатели."""

    def __init__(self, lot_storage, auction_controller, notification_service, view_storage):
        super().__init__(lot_storage, auction_controller, notification_service)
        self.history_depth = 50
        self.views = view_storage

    def open_lot(self, lot_id: int, user):
        auction = super().open_lot(lot_id, user)
        if user is not None and user.role == Role.BUYER:
            self.views.add(LotView(user, auction.lot, now()), self.history_depth)
        return auction
