from controllers.auto_bid_controller import AutoBidController
from controllers.auction_controller import AuctionController
from controllers.format_auction_controller import FormatAuctionController


class AutoBidFormatController(AutoBidController, FormatAuctionController):
    """Сочетание двух направлений: нужно Сборщику, когда подключены и «Автоматические ставки», и «Форматы торгов»
    (оба расширяют AuctionController). Собственных правил не добавляет."""

    def __init__(self, auction_storage, format, notification_service, scheduler, payment_controller,
                 auto_bid_storage, formats: dict):
        AuctionController.__init__(self, auction_storage, format, notification_service, scheduler, payment_controller)
        self.auto_bids = auto_bid_storage
        self.formats = formats
        self.choices = []
