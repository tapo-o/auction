from datetime import datetime

from domain.time import now
from domain.notification_status import NotificationStatus
from domain.notification_type import NotificationType

_TEXTS = {
    NotificationType.MODERATION_RESULT: "Модератор проверил ваш лот. Результат и комментарий смотрите в разделе «Мои лоты».",
    NotificationType.BID_OUTBID: "Ваша ставка перебита. Сделайте новую ставку, чтобы вернуть лидерство.",
    NotificationType.AUCTION_END: "Торги по вашему лоту завершены, но не состоялись: победителя нет.",
    NotificationType.PAYMENT: "Есть новости по оплате сделки. Статус смотрите в разделе «Оплаты» или «Мои лоты».",
    NotificationType.COMPLAINT_DECISION: "Модератор принял решение по жалобе.",
}


class Notification:
    """Связь: получатель (User). Текст по умолчанию определяется видом уведомления."""

    def __init__(self, recipient, kind: NotificationType, id: int = 0,
                 status: NotificationStatus = NotificationStatus.SENT, send_count: int = 0,
                 confirmed_at: datetime | None = None, text: str | None = None,
                 max_sends: int = 3, created_at: datetime | None = None):
        self.id = id
        self.recipient = recipient
        self.kind = kind
        self.text = text if text is not None else _TEXTS[kind]
        self.status = status
        self.send_count = send_count
        self.confirmed_at = confirmed_at
        self.max_sends = max_sends
        self.created_at = created_at or now()   # время создания (показывается в списке уведомлений)

    def mark_send(self) -> None:
        self.send_count += 1
        self.status = NotificationStatus.SENT

    def confirm(self, time: datetime) -> None:
        self.status = NotificationStatus.DELIVERED
        self.confirmed_at = time

    def can_retry(self) -> bool:
        """Истинно, пока send_count меньше максимального числа отправок (по умолчанию 3)."""
        return self.send_count < self.max_sends

    def mark_undelivered(self) -> None:
        self.status = NotificationStatus.UNDELIVERED
