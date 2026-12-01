from controllers.auction_controller import AuctionController
from domain.format_choice import FormatChoice
from domain.rule_violation import RuleViolation
from domain.time import now


class FormatAuctionController(AuctionController):
    """Направление «Альтернативные форматы торгов»: формат аукциона выбирает продавец при выставлении лота.
    Выборы хранятся в памяти; для лота без выбора действует базовый (классический) формат."""

    def __init__(self, auction_storage, format, notification_service, scheduler, payment_controller, formats: dict):
        super().__init__(auction_storage, format, notification_service, scheduler, payment_controller)
        self.formats = formats
        self.choices: list[FormatChoice] = []

    def choose_format(self, lot, name_format: str) -> None:
        format = self.formats.get(name_format)
        if format is None:
            raise RuleViolation("Неизвестный формат торгов")
        self.choices = [v for v in self.choices if v.lot.id != lot.id]
        self.choices.append(FormatChoice(lot, format, now()))

    def open_auction(self, lot) -> None:
        choice = next((v for v in self.choices if v.lot.id == lot.id), None)
        self._open(lot, choice.format if choice is not None else self.format)
