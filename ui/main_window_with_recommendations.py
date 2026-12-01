from domain.role import Role
from ui.main_window import MainWindow


class MainWindowWithRecommendations(MainWindow):
    """Направление «Система рекомендаций»: в меню покупателя добавлен пункт «Рекомендации»."""

    def __init__(self, user_session, user_controller, catalog, seller_window, payments, notifications, panel,
                 recommendations_window):
        super().__init__(user_session, user_controller, catalog, seller_window, payments, notifications, panel)
        self.recommendations_window = recommendations_window

    def open_recommendations(self):
        return self.recommendations_window._open()

    def _items(self) -> list:
        items = super()._items()
        user = self.user_session.current_user
        if user is not None and user.role == Role.BUYER:
            items.insert(1, ("Рекомендации", "/recommendations"))
        return items
