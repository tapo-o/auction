from datetime import datetime

from domain.category import Category
from domain.rule_violation import RuleViolation
from domain.role import Role
from domain.auction_status import AuctionStatus
from domain.lot_status import LotStatus
from domain.notification_type import NotificationType
from domain.lot import Lot
from domain.time import now


class LotController:
    def __init__(self, lot_storage, auction_controller, notification_service):
        self.max_photos = 10
        self.storage = lot_storage
        self.bidding = auction_controller
        self.service = notification_service

    def create_lot(self, seller, name: str, description: str, photos: list, category: Category,
                   start_price: float, bid_step: float, reserve_price: float | None,
                   end_time: datetime) -> Lot:
        if seller is None or seller.role != Role.SELLER or seller.blocked:
            raise RuleViolation("Выставлять лоты может только незаблокированный продавец")
        if not (name or "").strip() or not (description or "").strip():
            raise RuleViolation("Заполните название и описание лота")
        if category is None:
            raise RuleViolation("Выберите категорию")
        if len(photos) > self.max_photos:
            raise RuleViolation(f"Фотографий не больше {self.max_photos}")
        if start_price <= 0 or bid_step <= 0:
            raise RuleViolation("Стартовая цена и шаг ставки должны быть больше нуля")
        if reserve_price is not None and reserve_price < start_price:
            raise RuleViolation("Резервная цена не может быть меньше стартовой")
        if end_time <= now():
            raise RuleViolation("Время окончания торгов должно быть в будущем")
        lot = Lot(0, seller, category, name.strip(), description.strip(), photos, start_price,
                  bid_step, reserve_price, end_time)
        self.storage.add(lot)  # входное действие состояния «На модерации»
        return lot

    def find_lots(self, category: Category | None) -> list:
        if category is None:
            return self.storage.find_by_status(LotStatus.PUBLISHED)
        return [l for l in self.storage.find_by_category(category) if l.status == LotStatus.PUBLISHED]

    def open_lot(self, lot_id: int, user):
        lot = self.storage.find(lot_id)
        if lot is None:
            raise RuleViolation("Лот не найден")
        visible = lot.status == LotStatus.PUBLISHED or (
            user is not None and (user.role == Role.MODERATOR or user.id == lot.seller.id))
        if not visible:
            raise RuleViolation("Лот недоступен для просмотра")
        auction = self.bidding.auction_by_lot(lot)
        if auction is None:
            raise RuleViolation("По этому лоту нет аукциона")
        return auction

    def seller_lots(self, seller) -> list:
        return self.storage.find_by_seller(seller)

    def lots_on_moderation(self) -> list:
        return self.storage.find_by_status(LotStatus.ON_MODERATION)

    def approve(self, lot_id: int) -> None:
        lot = self._find_lot(lot_id)
        lot.publish()
        self.storage.add(lot)
        self.bidding.open_auction(lot)  # входное действие состояния «Опубликован»
        self.service.notify(lot.seller, NotificationType.MODERATION_RESULT,
                            f"Лот «{lot.name}» одобрен и выставлен на торги")

    def reject(self, lot_id: int, comment: str) -> None:
        if not (comment or "").strip():
            raise RuleViolation("Укажите комментарий с причиной отклонения")
        lot = self._find_lot(lot_id)
        lot.reject(comment.strip())
        self.storage.add(lot)
        self.service.notify(lot.seller, NotificationType.MODERATION_RESULT,
                            f"Лот «{lot.name}» отклонён: {comment.strip()}")

    def withdraw(self, lot: Lot) -> None:
        lot.withdraw()
        self.storage.add(lot)

    def withdraw_seller_lots(self, seller) -> None:
        """Снимает лоты заблокированного продавца: лоты на модерации и лоты, по которым торги ещё идут
        (открытые аукционы закрываются как несостоявшиеся). Уже проданные лоты и сделки не затрагиваются."""
        for lot in self.storage.find_by_seller(seller):
            if lot.status == LotStatus.ON_MODERATION:
                self.withdraw(lot)
            elif lot.status == LotStatus.PUBLISHED:
                auction = self.bidding.auction_by_lot(lot)
                if auction is None or auction.status == AuctionStatus.OPEN:
                    self.withdraw(lot)
                    if auction is not None:
                        self.bidding.on_timer(auction.id)   # лот снят – аукцион закрывается как несостоявшийся

    def categories(self) -> list:
        """Дополнительная операция: список категорий для выбора в окнах."""
        return self.storage.categories()

    def _find_lot(self, lot_id: int) -> Lot:
        lot = self.storage.find(lot_id)
        if lot is None:
            raise RuleViolation("Лот не найден")
        return lot
