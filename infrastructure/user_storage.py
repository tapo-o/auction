import threading

from infrastructure import db
from domain.user import User
from domain.role import Role


class UserStorage:
    def __init__(self, db_connection_string: str):
        self.table_name = "users"
        self._db = db.connect(db_connection_string)
        self._lock = threading.RLock()
        db.command(self._db, self._lock, f'''CREATE TABLE IF NOT EXISTS "{self.table_name}" (
            id INTEGER PRIMARY KEY AUTOINCREMENT, full_name TEXT NOT NULL, contact_data TEXT NOT NULL,
            login TEXT NOT NULL UNIQUE, password TEXT NOT NULL, rating REAL NOT NULL,
            role TEXT NOT NULL, blocked INTEGER NOT NULL)''')

    def add(self, user: User) -> None:
        """Добавляет нового пользователя (id == 0) или сохраняет изменения существующего."""
        values = (user.full_name, user.contact_data, user.login, user.password,
                    user.rating, user.role.value, int(user.blocked))
        if user.id:
            db.command(self._db, self._lock, f'''UPDATE "{self.table_name}" SET full_name=?, contact_data=?, login=?,
                password=?, rating=?, role=?, blocked=? WHERE id=?''', values + (user.id,))
        else:
            user.id = db.command(self._db, self._lock, f'''INSERT INTO "{self.table_name}"
                (full_name, contact_data, login, password, rating, role, blocked) VALUES (?,?,?,?,?,?,?)''', values)

    def find_by_login(self, login: str) -> User | None:
        row = db.query(self._db, self._lock, f'SELECT * FROM "{self.table_name}" WHERE login=?', (login,))
        return self._from_row(row[0]) if row else None

    def find(self, id: int) -> User | None:
        """Дополнительная операция: нужна другим хранилищам, чтобы восстановить связи по идентификатору."""
        row = db.query(self._db, self._lock, f'SELECT * FROM "{self.table_name}" WHERE id=?', (id,))
        return self._from_row(row[0]) if row else None

    @staticmethod
    def _from_row(s) -> User:
        return User(s["id"], s["full_name"], s["contact_data"], s["login"], s["password"], s["rating"],
                            Role(s["role"]), bool(s["blocked"]), hashed=True)
