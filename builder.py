import os
import threading

from infrastructure.payment_gateway import PaymentGateway
from infrastructure.photo_storage import PhotoStorage
from infrastructure.scheduler import Scheduler
from infrastructure.recommendation_service import RecommendationService
from infrastructure.notification_service import NotificationService
from infrastructure.auto_bid_storage import AutoBidStorage
from infrastructure.auction_storage import AuctionStorage
from infrastructure.complaint_storage import ComplaintStorage
from infrastructure.lot_storage import LotStorage
from infrastructure.payment_storage import PaymentStorage
from infrastructure.user_storage import UserStorage
from infrastructure.view_storage import ViewStorage
from infrastructure.notification_storage import NotificationStorage
from controllers.auto_bid_controller import AutoBidController
from controllers.auto_bid_format_controller import AutoBidFormatController
from controllers.complaint_controller import ComplaintController
from controllers.lot_controller import LotController
from controllers.lot_history_controller import LotHistoryController
from controllers.payment_controller import PaymentController
from controllers.user_controller import UserController
from controllers.auction_controller import AuctionController
from controllers.format_auction_controller import FormatAuctionController
from domain.dutch_format import DutchFormat
from domain.classic_format import ClassicFormat
from domain.buy_now_format import BuyNowFormat
from domain.session import Session
from ui.main_window import MainWindow
from ui.main_window_with_recommendations import MainWindowWithRecommendations
from ui.auto_bid_window import AutoBidWindow
from ui.login_window import LoginWindow
from ui.complaint_window import ComplaintWindow
from ui.catalog_window import CatalogWindow
from ui.payment_window import PaymentWindow
from ui.seller_window import SellerWindow
from ui.seller_format_window import SellerFormatWindow
from ui.recommendations_window import RecommendationsWindow
from ui.auction_window import AuctionWindow
from ui.notifications_window import NotificationsWindow
from ui.moderator_panel import ModeratorPanel

DIRECTIONS = ("auto_bids", "formats", "recommendations")


class Builder:
    """Сборщик («injector»). Единственное место, где создаются хранилища, сервисы, контроллеры и окна.
    Направления развития подключаются здесь же: вместо базовых классов создаются их расширенные варианты."""

    def __init__(self, db_connection_string: str, directions=DIRECTIONS, start_scheduler: bool = True,
                 fee_percent: float = 5, upload_dir: str | None = None):
        self.db_connection_string = db_connection_string
        unknown = set(directions) - set(DIRECTIONS)
        if unknown:
            raise ValueError(f"Неизвестные направления: {sorted(unknown)}")
        self.directions = set(directions)
        self.start_scheduler = start_scheduler
        self.fee_percent = fee_percent
        # папка загруженных фото по умолчанию лежит рядом с файлом базы данных
        self.upload_dir = upload_dir or os.path.join(os.path.dirname(os.path.abspath(db_connection_string)), "uploads")

    def build(self) -> LoginWindow:
        string = self.db_connection_string
        auto_bids, auction_formats, recommendations = (n in self.directions for n in DIRECTIONS)

        # хранилища
        formats: dict = {}
        self.user_storage = UserStorage(string)
        self.lot_storage = LotStorage(string, self.user_storage)
        self.auction_storage = AuctionStorage(string, self.lot_storage, self.user_storage, formats)
        self.payment_storage = PaymentStorage(string, self.auction_storage, self.user_storage)
        self.complaint_storage = ComplaintStorage(string, self.payment_storage, self.user_storage)
        self.notification_storage = NotificationStorage(string, self.user_storage)
        if auto_bids:
            self.auto_bid_storage = AutoBidStorage(string, self.auction_storage, self.user_storage)
        if recommendations:
            self.view_storage = ViewStorage(string, self.lot_storage, self.user_storage)

        # планировщик, сервисы, платёжный шлюз (планировщик создаётся раньше сервиса уведомлений, которому он нужен)
        self.lock = threading.RLock()
        handlers: list = []
        self.scheduler = Scheduler(string, handlers, self.lock, start=self.start_scheduler)
        self.notification_service = NotificationService(self.notification_storage, self.scheduler)
        self.payment_gateway = PaymentGateway()
        self.photo_storage = PhotoStorage(self.upload_dir)

        # форматы торгов
        classic = ClassicFormat()
        formats[classic.name()] = classic
        if auction_formats:
            dutch = DutchFormat(self.auction_storage, self.scheduler)
            buy_now = BuyNowFormat()
            formats[dutch.name()] = dutch
            formats[buy_now.name()] = buy_now

        # сессия и контроллеры
        self.user_session = Session()
        self.user_controller = UserController(self.user_storage, self.user_session)
        self.payment_controller = PaymentController(
            self.payment_storage, self.lot_storage, self.payment_gateway, self.notification_service,
            self.scheduler, self.user_controller, self.fee_percent)
        base = (self.auction_storage, classic, self.notification_service, self.scheduler,
                   self.payment_controller)
        if auto_bids and auction_formats:
            self.auction_controller = AutoBidFormatController(*base, self.auto_bid_storage, formats)
        elif auto_bids:
            self.auction_controller = AutoBidController(*base, self.auto_bid_storage)
        elif auction_formats:
            self.auction_controller = FormatAuctionController(*base, formats)
        else:
            self.auction_controller = AuctionController(*base)
        if auction_formats:
            formats["dutch"].bidding = self.auction_controller
        if recommendations:
            self.lot_controller = LotHistoryController(
                self.lot_storage, self.auction_controller, self.notification_service, self.view_storage)
        else:
            self.lot_controller = LotController(self.lot_storage, self.auction_controller, self.notification_service)
        self.complaint_controller = ComplaintController(
            self.complaint_storage, self.lot_controller, self.user_controller, self.notification_service)

        # обработчики таймера (связь «обработчики» планировщика)
        handlers.extend([self.notification_service, self.auction_controller, self.payment_controller])
        if auction_formats:
            handlers.append(formats["dutch"])

        # окна
        auction_window = (AutoBidWindow(self.auction_controller, self.user_session) if auto_bids
                      else AuctionWindow(self.auction_controller, self.user_session))
        complaint_window = ComplaintWindow(self.complaint_controller, self.user_session)
        catalog_window = CatalogWindow(self.lot_controller, self.user_session, auction_window)
        seller_window = (SellerFormatWindow(self.lot_controller, self.auction_controller, self.user_session,
                                          self.photo_storage)
                        if auction_formats else SellerWindow(self.lot_controller, self.user_session, self.photo_storage))
        payment_window = PaymentWindow(self.payment_controller, self.user_session, complaint_window)
        notifications_window = NotificationsWindow(self.notification_service, self.user_session)
        panel = ModeratorPanel(self.lot_controller, self.complaint_controller, self.user_session)
        if recommendations:
            self.recommendation_service = RecommendationService(
                self.view_storage, self.lot_storage, self.auction_storage, self.payment_storage)
            recommendations_window = RecommendationsWindow(self.recommendation_service, self.lot_controller, auction_window, self.user_session)
            main = MainWindowWithRecommendations(
                self.user_session, self.user_controller, catalog_window, seller_window, payment_window,
                notifications_window, panel, recommendations_window)
        else:
            main = MainWindow(self.user_session, self.user_controller, catalog_window, seller_window,
                                  payment_window, notifications_window, panel)
        return LoginWindow(self.user_controller, main)
