import re

from domain.rule_violation import RuleViolation
from domain.user import User
from domain.role import Role


# \u0400-\u04FF – кириллица
_NAME = re.compile(r"[A-Za-z\u0400-\u04FF][A-Za-z\u0400-\u04FF .'-]*")
_LOGIN = re.compile(r"[A-Za-z][A-Za-z0-9_.-]{2,31}")
_EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}")
_PHONE = re.compile(r"\+?\d[\d ()-]{7,}\d")


class UserController:
    def __init__(self, user_storage, user_session):
        self.min_password_length = 8
        self.storage = user_storage
        self.user_session = user_session

    def register(self, full_name: str, contact_data: str, login: str, password: str, role: Role) -> User:
        full_name, contact_data, login = (full_name or "").strip(), (contact_data or "").strip(), (login or "").strip()
        password = password or ""
        self._check_input(full_name, contact_data, login, password)
        if role not in (Role.SELLER, Role.BUYER):
            raise RuleViolation("При регистрации можно выбрать роль продавца или покупателя")
        if self.storage.find_by_login(login) is not None:
            raise RuleViolation("Логин уже занят")
        user = User(0, full_name, contact_data, login, password, 0, role)
        self.storage.add(user)
        self.user_session.current_user = user
        return user

    def _check_input(self, full_name: str, contact_data: str, login: str, password: str) -> None:
        """Проверка корректности данных регистрации: имя, контакты, логин и пароль."""
        if not full_name or not contact_data or not login or not password:
            raise RuleViolation("Заполните все поля: имя, контактные данные, логин и пароль")
        if not 2 <= len(full_name) <= 60 or not _NAME.fullmatch(full_name):
            raise RuleViolation("Имя: от 2 до 60 символов, только буквы, пробелы, точка, дефис и апостроф")
        if len(contact_data) > 120 or not (_EMAIL.search(contact_data) or _PHONE.search(contact_data)):
            raise RuleViolation("Контактные данные должны содержать корректный e-mail или номер телефона")
        if not _LOGIN.fullmatch(login):
            raise RuleViolation(
                "Логин: от 3 до 32 символов, начинается с латинской буквы, дальше латинские буквы, цифры, «.», «-», «_»")
        if len(password) < self.min_password_length:
            raise RuleViolation(f"Пароль должен быть не короче {self.min_password_length} символов")
        if len(password) > 128 or password != password.strip() or " " in password:
            raise RuleViolation("Пароль: не длиннее 128 символов и без пробелов")
        if not re.search(r"[A-Za-z\u0400-\u04FF]", password) or not re.search(r"\d", password):
            raise RuleViolation("Пароль должен содержать хотя бы одну букву и одну цифру")
        if password.lower() == login.lower():
            raise RuleViolation("Пароль не должен совпадать с логином")

    def log_in(self, login: str, password: str) -> User:
        user = self.storage.find_by_login((login or "").strip())
        if user is None or not user.check_password(password or ""):
            raise RuleViolation("Неверный логин или пароль")
        if user.blocked:
            raise RuleViolation("Учётная запись заблокирована")
        self.user_session.current_user = user
        return user

    def log_out(self) -> None:
        self.user_session.current_user = None

    def block(self, user: User) -> None:
        user.block()
        self.user_session.close_for_user(user.id)   # заблокированный пользователь выходит из системы сразу
        self.storage.add(user)

    def refresh_rating(self, user: User, change: float) -> None:
        user.change_rating(change)
        self.storage.add(user)
