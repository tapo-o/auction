"""Создание учётной записи модератора (модераторов создаёт администрация платформы).
Использование:  python admin.py <логин> <пароль> "<имя>" ["<контакты>"]"""
import os
import sys

from domain.user import User
from domain.role import Role
from builder import Builder


def main() -> None:
    if len(sys.argv) < 4:
        sys.exit(__doc__)
    login, password, full_name = sys.argv[1:4]
    contacts = sys.argv[4] if len(sys.argv) > 4 else "moderator@auction.example"
    builder = Builder(os.environ.get("AUCTION_DB", "auction.db"), start_scheduler=False)
    builder.build()
    if builder.user_storage.find_by_login(login) is not None:
        sys.exit("Логин уже занят")
    builder.user_storage.add(User(0, full_name, contacts, login, password, 0, Role.MODERATOR))
    print(f"Модератор «{login}» создан")


if __name__ == "__main__":
    main()
