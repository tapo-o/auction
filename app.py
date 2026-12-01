import logging
import os

from builder import DIRECTIONS, Builder
from ui import routes


class Application:
    """Точка входа. Создаёт Сборщик, собирает объекты и запускает веб-сервер Flask.
    База данных – переменная окружения AUCTION_DB (по умолчанию auction.db); папка фото – AUCTION_UPLOADS;
    подключаемые направления развития – AUCTION_DIRECTIONS (через запятую: auto_bids,formats,recommendations;
    по умолчанию все; пусто – только базовая программа)."""

    def __init__(self, address: str = "127.0.0.1", port: int = 5000):
        self.address = address
        self.port = port

    def run(self) -> None:
        db_string = os.environ.get("AUCTION_DB", "auction.db")
        setting = os.environ.get("AUCTION_DIRECTIONS")
        directions = DIRECTIONS if setting is None else tuple(n.strip() for n in setting.split(",") if n.strip())
        builder = Builder(db_string, directions, upload_dir=os.environ.get("AUCTION_UPLOADS"))
        login_window = builder.build()          # первая страница – окно входа
        server = routes.create(login_window, builder.lock, os.environ.get("AUCTION_SECRET"))
        # операции платёжного шлюза и ошибки планировщика выводятся в консоль
        logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(name)s] %(message)s", datefmt="%H:%M:%S")
        print(f"Аукцион запущен: откройте в браузере http://{self.address}:{self.port}")
        print(f"База данных: {db_string}; папка фотографий: {builder.upload_dir}")
        print(f"Подключённые направления: {', '.join(sorted(builder.directions)) or 'нет (базовая программа)'}")
        print("Остановить сервер: Ctrl+C")
        server.run(host=self.address, port=self.port, threaded=True)


if __name__ == "__main__":
    Application(os.environ.get("AUCTION_HOST", "127.0.0.1"), int(os.environ.get("AUCTION_PORT", "5000"))).run()
