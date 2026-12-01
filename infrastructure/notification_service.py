from infrastructure.timer_handler import TimerHandler
from domain.notification_status import NotificationStatus
from domain.notification_type import NotificationType
from domain.notification import Notification
from domain.time import now
from datetime import timedelta


class NotificationService(TimerHandler):
    def __init__(self, notification_storage, scheduler):
        self.retry_interval_min = 60
        self.max_sends = 3
        self.storage = notification_storage
        self.scheduler = scheduler

    def notify(self, recipient, kind: NotificationType, text: str | None = None) -> None:
        """Создаёт уведомление. Текст с подробностями (лот, цена, срок) передаёт вызывающий контроллер;
        без него берётся типовой текст по виду уведомления."""
        notification = Notification(recipient, kind, text=text, max_sends=self.max_sends)
        notification.mark_send()
        self.storage.add(notification)
        self._schedule_retry(notification)

    def user_notifications(self, user) -> list:
        return self.storage.find_by_recipient(user)

    def confirm_receipt(self, notification_id: int) -> None:
        notification = self.storage.find(notification_id)
        if notification is None or notification.status != NotificationStatus.SENT:
            return
        notification.confirm(now())
        self.storage.add(notification)

    def confirm_all(self, user) -> None:
        """Подтверждает получение всех неподтверждённых уведомлений пользователя одним действием."""
        for notification in self.storage.find_by_recipient(user):
            if notification.status == NotificationStatus.SENT:
                notification.confirm(now())
                self.storage.add(notification)

    def on_timer(self, id: int) -> None:
        notification = self.storage.find(id)
        if notification is None or notification.status != NotificationStatus.SENT:
            return  # уже доставлено или помечено «не доставлено»
        notification.max_sends = self.max_sends
        if notification.can_retry():
            notification.mark_send()
            self.storage.add(notification)
            self._schedule_retry(notification)
        else:
            notification.mark_undelivered()
            self.storage.add(notification)

    def _schedule_retry(self, notification: Notification) -> None:
        self.scheduler.schedule(now() + timedelta(minutes=self.retry_interval_min), self, notification.id)
