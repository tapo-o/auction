from datetime import timedelta

import pytest

from domain.user import User
from domain.role import Role
from domain.time import now
from builder import Builder


class System:
    """Собранная программа для тестов: окна, контроллеры и помощники «войти как…»."""

    def __init__(self, path, directions):
        self.builder = Builder(str(path / "test.db"), directions, start_scheduler=False)
        self.login_window = self.builder.build()
        self.main = self.login_window.main
        self.user_session = self.builder.user_session

    def __getattr__(self, full_name):
        return getattr(self.builder, full_name)

    def login_as(self, login: str):
        """Переключает текущую сессию на пользователя с этим логином (вход по логину)."""
        self.user_session.id = "user_session-" + login
        return self

    def register(self, login: str, role: Role) -> User:
        self.user_session.id = "user_session-" + login
        self.login_window.register("Иван Тестов", f"{login}@example.com", login, "password123", role)
        return self.user_session.current_user

    def create_moderator(self, login: str = "moder") -> User:
        if self.user_storage.find_by_login(login) is None:
            self.user_storage.add(User(0, "Модератор", "m@x", login, "password123", 0, Role.MODERATOR))
        self.user_session.id = "user_session-" + login
        self.login_window.log_in(login, "password123")
        return self.user_session.current_user

    def put_up_lot(self, seller: str, **form):
        """Продавец заполняет форму лота (SellerWindow.send_lot)."""
        self.login_as(seller)
        window = self.main.open_my_lots()
        values = {"name": "Фотоаппарат", "description": "Зеркальный", "photos": "http://x/1.jpg",
                    "category": "1", "end_time": (now() + timedelta(hours=3)).isoformat(timespec="minutes"),
                    "start_price": "300", "bid_step": "20", "reserve_price": ""}
        values.update(form)
        window.form = values
        return window.send_lot()

    def publish(self, lot) -> None:
        self.create_moderator("moder")
        self.main.open_moderator_panel().approve_lot(lot.id)


@pytest.fixture
def base(tmp_path):
    return System(tmp_path, ())


@pytest.fixture
def full(tmp_path):
    return System(tmp_path, ("auto_bids", "formats", "recommendations"))
