from domain.role import Role
from ui.access_denied import AccessDenied


class MainWindow:
    """Меню и главная страница; пункты меню зависят от роли из Session."""

    def __init__(self, user_session, user_controller, catalog, seller_window, payments, notifications, panel):
        self.user_name = ""
        self.role = None
        self.user_session = user_session
        self.controller = user_controller
        self.catalog = catalog
        self.seller_window = seller_window
        self.payments = payments
        self.notifications = notifications
        self.panel = panel

    def show(self):
        user = self.user_session.current_user
        if user is None:
            raise AccessDenied("Требуется вход")
        self.user_name = user.full_name
        self.role = user.role
        return self

    def open_catalog(self):
        return self.catalog._open()

    def open_my_lots(self):
        return self.seller_window._open()

    def open_payments(self):
        return self.payments._open()

    def open_notifications(self):
        return self.notifications._open()

    def open_moderator_panel(self):
        return self.panel._open()

    def log_out(self) -> None:
        self.controller.log_out()

    def _items(self) -> list:
        """Пункты меню для роли текущего пользователя: (подпись, адрес). Недоступные роли пункты не показываются."""
        user = self.user_session.current_user
        if user is None:
            return []
        count = self.notifications._count()
        notifications = ("Уведомления" + (f" ({count})" if count else ""), "/notifications")
        if user.role == Role.BUYER:
            return [("Каталог", "/catalog"), ("Оплаты", "/payments"), notifications, ("Выйти", "/logout")]
        if user.role == Role.SELLER:
            return [("Каталог", "/catalog"), ("Мои лоты", "/my-lots"), notifications, ("Выйти", "/logout")]
        return [("Панель модератора", "/moderation"), notifications, ("Выйти", "/logout")]
