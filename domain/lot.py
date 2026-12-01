from datetime import datetime

from domain.rule_violation import RuleViolation
from domain.lot_status import LotStatus


class Lot:
    """Связи: продавец (User, 1), категория (Category, 1)."""

    def __init__(self, id: int, seller, category, name: str, description: str, photos: list,
                 start_price: float, bid_step: float, reserve_price: float | None,
                 end_time: datetime, status: LotStatus = LotStatus.ON_MODERATION,
                 moderator_comment: str | None = None):
        self.id = id
        self.seller = seller
        self.category = category
        self.name = name
        self.description = description
        self.photos = list(photos)
        self.start_price = start_price
        self.bid_step = bid_step
        self.reserve_price = reserve_price
        self.end_time = end_time
        self.status = status
        self.moderator_comment = moderator_comment

    def publish(self) -> None:
        if self.status != LotStatus.ON_MODERATION:
            raise RuleViolation("Опубликовать можно только лот, находящийся на модерации")
        self.status = LotStatus.PUBLISHED

    def reject(self, comment: str) -> None:
        if self.status != LotStatus.ON_MODERATION:
            raise RuleViolation("Отклонить можно только лот, находящийся на модерации")
        self.moderator_comment = comment
        self.status = LotStatus.REJECTED

    def withdraw(self) -> None:
        self.status = LotStatus.WITHDRAWN

    def mark_sold(self) -> None:
        self.status = LotStatus.SOLD
