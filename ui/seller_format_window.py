from domain.rule_violation import RuleViolation
from ui.seller_window import SellerWindow


class SellerFormatWindow(SellerWindow):
    """Направление «Альтернативные форматы торгов»: в форму лота добавлен блок «Формат торгов»."""

    def __init__(self, lot_controller, format_auction_controller, user_session, photo_storage):
        super().__init__(lot_controller, user_session, photo_storage)
        self.selected_format = "classic"
        self.auction_formats = format_auction_controller
        self.format_names = list(format_auction_controller.formats)

    def choose_format(self, name_format: str) -> None:
        self.selected_format = name_format

    def send_lot(self):
        lot = super().send_lot()
        if lot is not None:
            try:
                self.auction_formats.choose_format(lot, self.selected_format)
            except RuleViolation as error:
                self.error = str(error)
        return lot
