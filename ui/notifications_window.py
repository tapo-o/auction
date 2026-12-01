from domain.notification_status import NotificationStatus
from ui.access_denied import AccessDenied


class NotificationsWindow:
    def __init__(self, notification_service, user_session):
        self.unconfirmed_count = 0
        self.notifications: list = []
        self.error = ""
        self.service = notification_service
        self.user_session = user_session

    def _open(self):
        user = self.user_session.current_user
        if user is None:
            raise AccessDenied("Требуется вход")
        self.show_notifications(self.service.user_notifications(user))
        return self

    def show_notifications(self, notifications: list) -> None:
        self.notifications = notifications
        self.unconfirmed_count = sum(1 for u in notifications if u.status == NotificationStatus.SENT)

    def confirm_receipt(self, notification_id: int) -> None:
        user = self.user_session.current_user
        own = self.service.user_notifications(user)
        if notification_id not in {u.id for u in own}:
            self.error = "Это не ваше уведомление"
        else:
            self.service.confirm_receipt(notification_id)
        self.show_notifications(self.service.user_notifications(user))

    def confirm_all(self) -> None:
        """Кнопка «Принять все»: подтверждает получение всех уведомлений пользователя."""
        user = self.user_session.current_user
        self.service.confirm_all(user)
        self.show_notifications(self.service.user_notifications(user))

    def _count(self) -> int:
        """Число неподтверждённых уведомлений текущего пользователя (для пункта меню на каждой странице)."""
        user = self.user_session.current_user
        if user is None:
            return 0
        return sum(1 for u in self.service.user_notifications(user)
                   if u.status == NotificationStatus.SENT)
