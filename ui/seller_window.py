from datetime import datetime

from domain.rule_violation import RuleViolation
from domain.role import Role
from ui.access_denied import AccessDenied


class SellerWindow:
    """Новый лот и «Мои лоты». Значения полей формы приходят в словаре form, загруженные фото – в списке files."""

    def __init__(self, lot_controller, user_session, photo_storage):
        self.selected_lot_id = None
        self.lots: list = []
        self.prices: dict = {}
        self.categories: list = []
        self.auction = None
        self.form: dict = {}
        self.files: list = []   # загруженные файлы фотографий (поле «Фотографии»)
        self.error = ""
        self.controller = lot_controller
        self.user_session = user_session
        self.photo_storage = photo_storage

    def _open(self):
        user = self.user_session.current_user
        if user is None or user.role != Role.SELLER:
            raise AccessDenied("Окно доступно только продавцу")
        self.categories = self.controller.categories()
        self.show_my_lots(self.controller.seller_lots(user))
        return self

    def send_lot(self):
        """Создаёт лот из self.form и self.files и отправляет его на модерацию. Возвращает созданный Lot (None при ошибке)."""
        f = self.form
        photos: list = []
        try:
            category = next((k for k in self.categories if str(k.id) == str(f.get("category"))), None)
            files = [file for file in self.files if file.filename]
            if len(files) > self.controller.max_photos:
                raise RuleViolation(f"Фотографий не больше {self.controller.max_photos}")
            photos = [self.photo_storage.save(file) for file in files]
            reserve = (f.get("reserve_price") or "").strip()
            lot = self.controller.create_lot(
                self.user_session.current_user, f.get("name", ""), f.get("description", ""), photos,
                category, self._count(f.get("start_price")), self._count(f.get("bid_step")),
                self._count(reserve) if reserve else None, self._date(f.get("end_time")))
        except (RuleViolation, ValueError) as error:
            for url in photos:      # лот не создан – загруженные фото не нужны
                self.photo_storage.delete(url)
            self.error = str(error)
            return None
        self.show_my_lots(self.controller.seller_lots(self.user_session.current_user))
        return lot

    def show_my_lots(self, lots: list) -> None:
        self.lots = lots
        # текущая цена аукциона по каждому лоту (у лота на модерации аукциона ещё нет)
        self.prices = {}
        for lot in lots:
            auction = self.controller.bidding.auction_by_lot(lot)
            if auction is not None:
                self.prices[lot.id] = auction.current_price

    def track_auction(self, lot_id: int) -> None:
        self.selected_lot_id = lot_id
        user = self.user_session.current_user
        if lot_id not in {l.id for l in self.controller.seller_lots(user)}:
            self.error = "Это не ваш лот"
            return
        try:
            self.auction = self.controller.open_lot(lot_id, user)
        except RuleViolation as error:
            self.auction = None
            self.error = str(error)

    @staticmethod
    def _count(text) -> float:
        try:
            return float(str(text).replace(",", ".").strip())
        except ValueError:
            raise ValueError("Цены и шаг ставки нужно вводить числами")

    @staticmethod
    def _date(text) -> datetime:
        try:
            return datetime.fromisoformat(str(text).strip())
        except ValueError:
            raise ValueError("Укажите время окончания торгов")
