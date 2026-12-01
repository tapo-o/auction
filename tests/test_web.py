"""Прохождение по окнам через веб-интерфейс Flask."""
import io
import os
from datetime import timedelta

import pytest

from domain.user import User
from domain.role import Role
from domain.lot_status import LotStatus
from domain.time import now
from tests.conftest import System
from ui import routes


@pytest.fixture
def site(tmp_path):
    s = System(tmp_path, ("auto_bids", "formats", "recommendations"))
    s.user_storage.add(User(0, "Модератор", "m", "moder", "password123", 0, Role.MODERATOR))
    app = routes.create(s.login_window, s.lock, "test")
    return s, app


def client(app):
    return app.test_client()


def text(response) -> str:
    return response.get_data(as_text=True)


def png_file(name="photo.png"):
    """Минимальное настоящее PNG-изображение 1x1 для загрузки через форму."""
    data = (b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x06\x00\x00\x00\x1f\x15\xc4\x89"
            b"\x00\x00\x00\rIDATx\x9cc\xf8\xff\xff?\x00\x05\xfe\x02\xfe\xa7\x9a\xa0\xa0\x00\x00\x00\x00IEND\xaeB`\x82")
    return io.BytesIO(data), name


def test_full_path_via_web(site):
    s, app = site
    seller, buyer, moderator = client(app), client(app), client(app)

    assert "Регистрация" in text(seller.get("/login"))
    assert seller.get("/catalog").headers["Location"] == "/login"     # без входа – на страницу входа

    # регистрация и вход
    response = seller.post("/register", data={"full_name": "Пётр Петров", "contact_data": "petr@example.com", "login": "petr",
                                              "password": "password123", "role": "seller"})
    assert response.headers["Location"] == "/home"
    response = buyer.post("/register", data={"full_name": "Иван Иванов", "contact_data": "ivan@example.com", "login": "ivan",
                                             "password": "password123", "role": "buyer"})
    assert response.headers["Location"] == "/home"
    assert "Логин уже занят" in text(client(app).post("/register", data={
        "full_name": "Иван Сидоров", "contact_data": "sidorov@example.com", "login": "ivan", "password": "password123", "role": "buyer"}))
    page = text(client(app).post("/register", data={"full_name": "Иван Сидоров", "contact_data": "нет контактов",
                                                    "login": "sidorov", "password": "password123", "role": "buyer"}))
    assert "корректный e-mail или номер телефона" in page and 'value="Иван Сидоров"' in page   # поля не теряются
    assert "Неверный логин или пароль" in text(client(app).post("/login", data={"login": "ivan", "password": "no"}))
    home = text(seller.get("/home"))
    assert "Мои лоты" in home and "Петров П. (продавец)" in home and "Здравствуйте, Пётр!" in home
    assert "Мои лоты" not in text(buyer.get("/home"))
    assert buyer.get("/my-lots").headers["Location"] == "/home"      # маршрут проверяет роль

    # продавец выставляет лот с фотографиями из файлов
    end = (now() + timedelta(hours=3)).strftime("%Y-%m-%dT%H:%M")
    form = {"name": "Фотоаппарат Z5", "description": "Зеркальный", "category": "1", "end_time": end,
            "start_price": "300", "bid_step": "20", "reserve_price": "", "format": "classic"}
    bad = seller.post("/my-lots/new", data={**form, "photos": (io.BytesIO(b"not an image"), "fake.png")},
                      content_type="multipart/form-data")
    assert "не является изображением" in text(bad)
    bad = seller.post("/my-lots/new", data={**form, "photos": (io.BytesIO(b"text"), "notes.txt")},
                      content_type="multipart/form-data")
    assert "не подходит" in text(bad)
    response = seller.post("/my-lots/new", data={**form, "photos": [png_file("a.png"), png_file("b.png")]},
                           content_type="multipart/form-data")
    assert response.headers["Location"] == "/my-lots"
    assert "на модерации" in text(seller.get("/my-lots"))
    lot = s.lot_storage.find_by_status(LotStatus.ON_MODERATION)[0]
    assert len(lot.photos) == 2 and all(p.startswith("/uploads/") for p in lot.photos)
    assert seller.get(lot.photos[0]).status_code == 200                 # файл отдаётся по адресу
    assert seller.get(lot.photos[0]).data.startswith(b"\x89PNG")
    assert len(os.listdir(s.upload_dir)) == 2                           # неудачные загрузки не оставили файлов

    # модератор видит фото и одобряет
    moderator.post("/login", data={"login": "moder", "password": "password123"})
    page = text(moderator.get("/moderation"))
    assert "Фотоаппарат Z5" in page and lot.photos[0] in page
    moderator.post(f"/moderation/lot/{lot.id}/approve")

    # покупатель находит лот и делает ставки
    assert "Фотоаппарат Z5" in text(buyer.get("/catalog"))
    assert "Лоты в категории «Электроника»" in text(buyer.get("/catalog?category=1"))
    page = text(buyer.get(f"/auction/{lot.id}"))
    assert "Сделать ставку" in page and "Задать лимит" in page and lot.photos[0] in page
    response = buyer.post(f"/auction/{lot.id}/bid", data={"amount": "310"})
    assert "Ставка меньше допустимой: минимум 320 руб." in text(response)
    response = buyer.post(f"/auction/{lot.id}/bid", data={"amount": "320"})
    assert response.headers["Location"].startswith(f"/auction/{lot.id}")
    price = buyer.get(f"/auction/{lot.id}/price").get_json()
    assert price["price"] == 320 and price["bid_count"] == 1 and price["min_bid"] == 340
    assert seller.get(f"/auction/{lot.id}/price").status_code == 404   # продавец карточку не открывал

    # продавец отслеживает торги, уведомления подтверждаются
    assert "Ход торгов" in text(seller.get(f"/my-lots/{lot.id}/track"))
    assert "Уведомления (1)" in text(seller.get("/home"))
    page = text(seller.get("/notifications"))
    assert "Подтвердить получение" in page and "результатМодерации" in page
    assert "Лот «Фотоаппарат Z5» одобрен и выставлен на торги" in page
    id = s.notification_storage.find_by_recipient(s.user_storage.find_by_login("petr"))[0].id
    assert "✓ получено" in text(seller.post(f"/notifications/{id}/confirm"))

    # конец торгов, оплата, жалоба
    auction = s.auction_storage.find_by_lot(lot)
    s.auction_controller.on_timer(auction.id)
    page = text(buyer.get("/payments"))
    assert "ожидает" in page and "Подать жалобу" in page
    assert "Вы выиграли лот «Фотоаппарат Z5». Оплатите до" in text(buyer.get("/notifications"))
    payment = s.payment_storage.find_by_buyer(s.user_storage.find_by_login("ivan"))[0]
    assert "Жалоба по сделке" in text(buyer.get(f"/complaint?payment={payment.id}"))
    assert "Жалоба отправлена" in text(buyer.post(f"/complaint?payment={payment.id}", data={"text": "Долго ждать"}))
    buyer.post(f"/payments/{payment.id}/pay")
    assert "оплачена" in text(buyer.get("/payments"))
    assert "Долго ждать" in text(moderator.get("/moderation"))
    complaint = s.complaint_storage.find_unreviewed()[0]
    moderator.post(f"/moderation/complaint/{complaint.id}/dismiss")
    page = text(buyer.get(f"/complaint?payment={payment.id}"))
    assert "Статус: отклонена" in page and "жалоба признана необоснованной" in page
    assert "Жалоб на рассмотрении нет" in text(moderator.get("/moderation"))
    payments_page = text(buyer.get("/payments"))
    assert "оплачена" in payments_page and "жалоба рассмотрена: жалоба признана необоснованной" in payments_page
    assert "Отправить жалобу" not in text(buyer.get(f"/complaint?payment={payment.id}"))   # повторно подать нельзя
    page = text(buyer.get("/notifications"))
    assert "Принять все" in page
    page = text(buyer.post("/notifications/confirm-all"))
    assert "Принять все" not in page and "статус: отправлено" not in page
    assert buyer.get("/recommendations").status_code == 200
    assert buyer.get("/logout").headers["Location"] == "/login"
    assert buyer.get("/home").headers["Location"] == "/login"
