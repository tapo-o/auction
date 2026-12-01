import hashlib
import hmac
import os

from domain.role import Role


def _hash(password: str, salt: str | None = None) -> str:
    salt = salt or os.urandom(16).hex()
    h = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), bytes.fromhex(salt), 100_000).hex()
    return f"{salt}${h}"


class User:
    """Учётная запись. Атрибут password хранит хэш пароля (открытый пароль не хранится)."""

    def __init__(self, id: int, full_name: str, contact_data: str, login: str, password: str,
                 rating: float, role: Role, blocked: bool = False, hashed: bool = False):
        self.id = id
        self.full_name = full_name
        self.contact_data = contact_data
        self.login = login
        self.password = password if hashed else _hash(password)
        self.rating = rating
        self.role = role
        self.blocked = blocked

    def check_password(self, password: str) -> bool:
        salt, _ = self.password.split("$", 1)
        return hmac.compare_digest(_hash(password, salt), self.password)

    def block(self) -> None:
        self.blocked = True

    def change_rating(self, change: float) -> None:
        self.rating += change
