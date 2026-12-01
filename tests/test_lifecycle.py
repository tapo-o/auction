import pytest
from datetime import timedelta

from domain.role import Role
from domain.auction_status import AuctionStatus
from domain.complaint_status import ComplaintStatus
from domain.lot_status import LotStatus
from domain.payment_status import PaymentStatus
from domain.notification_status import NotificationStatus
from domain.notification_type import NotificationType
from domain.time import now
import infrastructure.scheduler as module_scheduler


def prepare(s):
    s.register("seller", Role.SELLER)
    lot = s.put_up_lot("seller")
    s.publish(lot)
    s.register("buyer", Role.BUYER)
    return lot


def test_registration_and_login(base):
    s = base
    s.login_as("a")
    s.login_window.register("Иван Иванов", "ivan@mail.example", "ivan1", "password123", Role.BUYER)
    s.login_window.register("Иван Иванов", "ivan@mail.example", "ivan1", "password123", Role.BUYER)
    assert s.login_window.error == "Логин уже занят"
    s.login_as("b")
    assert s.login_window.log_in("ivan1", "wrong") is None and "Неверный" in s.login_window.error
    assert s.login_window.log_in("ivan1", "password123") is not None
    s.user_controller.block(s.user_storage.find_by_login("ivan1"))
    assert s.user_session.current_user is None                # заблокированный пользователь вышел из системы сразу
    s.login_as("v")
    assert s.login_window.log_in("ivan1", "password123") is None and "заблокирована" in s.login_window.error


@pytest.mark.parametrize("full_name, contact, login, password, expected", [
    ("", "ivan@mail.example", "ivan1", "password123", "Заполните все поля"),
    ("И", "ivan@mail.example", "ivan1", "password123", "Имя:"),
    ("Иван 123", "ivan@mail.example", "ivan1", "password123", "Имя:"),
    ("Иван Иванов", "просто текст", "ivan1", "password123", "e-mail или номер телефона"),
    ("Иван Иванов", "ivan@mail", "ivan1", "password123", "e-mail или номер телефона"),
    ("Иван Иванов", "ivan@mail.example", "iv", "password123", "Логин:"),
    ("Иван Иванов", "ivan@mail.example", "иван", "password123", "Логин:"),
    ("Иван Иванов", "ivan@mail.example", "1ivan", "password123", "Логин:"),
    ("Иван Иванов", "ivan@mail.example", "ivan1", "short1", "не короче"),
    ("Иван Иванов", "ivan@mail.example", "ivan1", "onlyletters", "букву и одну цифру"),
    ("Иван Иванов", "ivan@mail.example", "ivan1", "12345678", "букву и одну цифру"),
    ("Иван Иванов", "ivan@mail.example", "ivan1", "pass word1", "без пробелов"),
    ("Иван Иванов", "ivan@mail.example", "ivan1234", "IVAN1234", "совпадать с логином"),
])
def test_registration_input_is_validated(base, full_name, contact, login, password, expected):
    s = base
    assert s.login_window.register(full_name, contact, login, password, Role.BUYER) is None
    assert expected in s.login_window.error
    assert s.user_storage.find_by_login(login) is None


@pytest.mark.parametrize("contact", ["ivan@mail.example", "+375 29 123-45-67", "ivan@mail.example, +375 29 1234567",
                                     "8 (029) 123-45-67"])
def test_registration_accepts_correct_contacts(base, contact):
    s = base
    assert s.login_window.register("Анна-Мария О'Нил", contact, "anna.m-1_x", "password123", Role.SELLER) is not None


def test_moderator_role_cannot_be_chosen_at_registration(base):
    s = base
    assert s.login_window.register("Иван Иванов", "ivan@mail.example", "ivan1", "password123", Role.MODERATOR) is None
    assert "продавца или покупателя" in s.login_window.error


def test_lot_passes_moderation_and_receives_auction(base):
    s = base
    s.register("seller", Role.SELLER)
    lot = s.put_up_lot("seller")
    assert lot.status == LotStatus.ON_MODERATION
    assert s.auction_storage.find_by_lot(lot) is None
    s.publish(lot)
    assert s.lot_storage.find(lot.id).status == LotStatus.PUBLISHED
    auction = s.auction_storage.find_by_lot(lot)
    assert auction.status == AuctionStatus.OPEN and auction.current_price == 300
    s.login_as("seller")
    notifications = s.main.open_notifications().notifications
    assert [u.kind for u in notifications] == [NotificationType.MODERATION_RESULT]


def test_rejection_lot_with_comment(base):
    s = base
    s.register("seller", Role.SELLER)
    lot = s.put_up_lot("seller")
    s.create_moderator()
    panel = s.main.open_moderator_panel()
    panel.reject_lot(lot.id, "")
    assert "комментарий" in panel.error
    panel.error = ""
    panel.reject_lot(lot.id, "Запрещённый товар")
    l = s.lot_storage.find(lot.id)
    assert l.status == LotStatus.REJECTED and l.moderator_comment == "Запрещённый товар"
    assert s.auction_storage.find_by_lot(l) is None


def test_roles_restrict_windows(base):
    s = base
    s.register("buyer", Role.BUYER)
    import pytest
    from ui.access_denied import AccessDenied
    for action in (s.main.open_my_lots, s.main.open_moderator_panel):
        with pytest.raises(AccessDenied):
            action()


def test_auction_without_bids_not_held(base):
    s = base
    lot = prepare(s)
    auction = s.auction_storage.find_by_lot(lot)
    s.auction_controller.on_timer(auction.id)
    assert s.auction_storage.find(auction.id).status == AuctionStatus.FAILED
    s.login_as("seller")
    kinds = [u.kind for u in s.main.open_notifications().notifications]
    assert NotificationType.AUCTION_END in kinds
    s.auction_controller.on_timer(auction.id)      # повторный вызов ничего не меняет
    assert len([u for u in s.main.open_notifications().notifications if u.kind == NotificationType.AUCTION_END]) == 1


def win(s, lot, amount=320):
    s.login_as("buyer")
    window = s.main.open_catalog().open_lot(lot.id)
    window.enter_bid(amount)
    auction = s.auction_storage.find_by_lot(lot)
    s.auction_controller.on_timer(auction.id)
    return auction


def test_winner_pays_lot(base):
    s = base
    lot = prepare(s)
    win(s, lot)
    window = s.main.open_payments()
    assert len(window.payments) == 1
    payment = window.payments[0]
    assert payment.status == PaymentStatus.PENDING and payment.amount == 320 and payment.fee == 16
    assert payment.payment_deadline - now() > timedelta(hours=47)
    window.pay(payment.id)
    payment = s.payment_storage.find(payment.id)
    assert payment.status == PaymentStatus.PAID
    assert s.lot_storage.find(lot.id).status == LotStatus.SOLD
    assert s.user_storage.find_by_login("buyer").rating == 1
    assert s.user_storage.find_by_login("seller").rating == 1
    assert any("перевод 304" in o for o in s.payment_gateway.log)
    s.payment_controller.on_timer(payment.id)       # срок истёк, но оплата уже проведена – ничего не меняется
    assert s.payment_storage.find(payment.id).status == PaymentStatus.PAID


def test_non_payment_cancels_deal_and_lowers_rating(base):
    s = base
    lot = prepare(s)
    win(s, lot)
    payment = s.payment_storage.find_by_buyer(s.user_storage.find_by_login("buyer"))[0]
    s.payment_controller.on_timer(payment.id)
    assert s.payment_storage.find(payment.id).status == PaymentStatus.CANCELLED
    assert s.user_storage.find_by_login("buyer").rating == -1
    s.login_as("buyer")
    window = s.main.open_payments()
    window.pay(payment.id)
    assert "уже обработана" in window.error


def test_foreign_payment_pay_cannot(base):
    s = base
    lot = prepare(s)
    win(s, lot)
    s.register("stranger", Role.BUYER)
    payment = s.payment_storage.find_by_buyer(s.user_storage.find_by_login("buyer"))[0]
    window = s.main.open_payments()
    window.pay(payment.id)
    assert window.error == "Это не ваша оплата"
    assert s.payment_storage.find(payment.id).status == PaymentStatus.PENDING


def test_notification_repeats_and_becomes_undelivered(base):
    s = base
    p = s.register("buyer", Role.BUYER)
    s.notification_service.notify(p, NotificationType.PAYMENT)
    id = s.notification_storage.find_by_recipient(p)[0].id
    for expected in (2, 3):
        s.notification_service.on_timer(id)
        u = s.notification_storage.find(id)
        assert u.send_count == expected and u.status == NotificationStatus.SENT
    s.notification_service.on_timer(id)
    assert s.notification_storage.find(id).status == NotificationStatus.UNDELIVERED
    s.notification_service.on_timer(id)              # дальше ничего не происходит
    assert s.notification_storage.find(id).send_count == 3


def test_confirmed_notification_not_repeats(base):
    s = base
    p = s.register("buyer", Role.BUYER)
    s.notification_service.notify(p, NotificationType.PAYMENT)
    id = s.notification_storage.find_by_recipient(p)[0].id
    s.notification_service.confirm_receipt(id)
    s.notification_service.on_timer(id)
    u = s.notification_storage.find(id)
    assert u.status == NotificationStatus.DELIVERED and u.send_count == 1


def test_scheduler_calls_handlers_by_due_deadline(base, monkeypatch):
    s = base
    p = s.register("buyer", Role.BUYER)
    s.notification_service.notify(p, NotificationType.PAYMENT)
    id = s.notification_storage.find_by_recipient(p)[0].id
    assert s.scheduler._check() == 0         # час ещё не прошёл
    future = now() + timedelta(minutes=61)
    monkeypatch.setattr(module_scheduler, "now", lambda: future)
    assert s.scheduler._check() >= 1
    assert s.notification_storage.find(id).send_count == 2


def test_complaint_and_decision_moderator(base):
    s = base
    lot = prepare(s)
    win(s, lot)
    s.login_as("buyer")
    payment = s.main.open_payments().payments[0]
    complaint_window = s.main.open_payments().open_complaint(payment.id)
    complaint_window.send_complaint("")
    assert "Опишите" in complaint_window.error
    complaint_window.error = ""
    complaint_window.send_complaint("Товар не соответствует описанию")
    assert complaint_window.message
    s.create_moderator()
    panel = s.main.open_moderator_panel()
    assert len(panel.complaints) == 1
    panel.withdraw_lot(panel.complaints[0].id)
    assert s.lot_storage.find(lot.id).status == LotStatus.WITHDRAWN
    assert s.complaint_storage.find_unreviewed() == []
    assert "лот снят" in complaint_window.decisions[payment.id][1]
    for login in ("buyer", "seller"):
        s.login_as(login)
        assert NotificationType.COMPLAINT_DECISION in [u.kind for u in s.main.open_notifications().notifications]


def test_blocking_violator_by_complaint(base):
    s = base
    lot = prepare(s)
    win(s, lot)
    s.login_as("buyer")
    payment = s.main.open_payments().payments[0]
    s.main.open_payments().open_complaint(payment.id).send_complaint("Продавец не отправил товар")
    s.create_moderator()
    panel = s.main.open_moderator_panel()
    panel.block_user(panel.complaints[0].id)
    assert s.user_storage.find_by_login("seller").blocked
    assert not s.user_storage.find_by_login("buyer").blocked


def test_withdrawn_lot_not_accepts_bids(base):
    s = base
    lot = prepare(s)
    s.lot_controller.withdraw(s.lot_storage.find(lot.id))
    s.login_as("buyer")
    auction = s.auction_storage.find_by_lot(lot)
    window = s.main.open_catalog().bidding
    window.show_auction(auction)
    window.enter_bid(320)
    assert window.error
    s.auction_controller.on_timer(auction.id)
    assert s.auction_storage.find(auction.id).status == AuctionStatus.FAILED


def test_blocking_seller_by_complaint_withdraws_lots_and_logs_him_out(base):
    s = base
    lot = prepare(s)                                    # опубликован, торги идут
    pending = s.put_up_lot("seller", name="Объектив")   # второй лот – ещё на модерации
    win(s, lot)                                         # сделка по первому лоту
    s.login_as("buyer")
    payment = s.main.open_payments().payments[0]
    s.main.open_payments().open_complaint(payment.id).send_complaint("Продавец не отправил товар")
    s.login_as("seller")
    assert s.login_window.log_in("seller", "password123") is not None   # продавец сейчас в системе
    s.create_moderator()
    panel = s.main.open_moderator_panel()
    panel.block_user(panel.complaints[0].id)
    assert s.user_storage.find_by_login("seller").blocked
    assert s.lot_storage.find(pending.id).status == LotStatus.WITHDRAWN
    s.login_as("seller")
    assert s.user_session.current_user is None          # сессия заблокированного продавца закрыта сразу


def test_blocking_seller_withdraws_published_lot_with_open_auction(base):
    s = base
    lot = prepare(s)
    s.login_as("buyer")
    s.main.open_catalog().open_lot(lot.id).enter_bid(320)
    sale = s.put_up_lot("seller", name="Второй")        # второй лот того же продавца
    s.publish(sale)
    seller = s.user_storage.find_by_login("seller")
    s.lot_controller.withdraw_seller_lots(seller)
    for item in (lot, sale):
        assert s.lot_storage.find(item.id).status == LotStatus.WITHDRAWN
        assert s.auction_storage.find_by_lot(item).status == AuctionStatus.FAILED


def test_blocking_does_not_touch_sold_lot_and_pending_deal(base):
    s = base
    lot = prepare(s)
    win(s, lot)                                          # торги окончены, ждём оплату
    s.lot_controller.withdraw_seller_lots(s.user_storage.find_by_login("seller"))
    assert s.lot_storage.find(lot.id).status == LotStatus.PUBLISHED     # сделка в процессе – лот не трогаем


def test_confirm_all_notifications(base):
    s = base
    user = s.register("buyer", Role.BUYER)
    for kind in (NotificationType.PAYMENT, NotificationType.BID_OUTBID, NotificationType.AUCTION_END):
        s.notification_service.notify(user, kind)
    window = s.main.open_notifications()
    assert window.unconfirmed_count == 3
    window.confirm_all()
    assert window.unconfirmed_count == 0
    assert all(n.status == NotificationStatus.DELIVERED and n.confirmed_at for n in window.notifications)
    s.notification_service.on_timer(window.notifications[0].id)         # повторов больше нет
    assert all(n.send_count == 1 for n in s.notification_storage.find_by_recipient(user))


def test_confirm_all_touches_only_own_notifications(base):
    s = base
    first = s.register("first", Role.BUYER)
    second = s.register("second", Role.BUYER)
    s.notification_service.notify(first, NotificationType.PAYMENT)
    s.notification_service.notify(second, NotificationType.PAYMENT)
    s.login_as("first")
    s.main.open_notifications().confirm_all()
    assert s.notification_storage.find_by_recipient(second)[0].status == NotificationStatus.SENT


def test_payment_shows_complaint_status(base):
    s = base
    lot = prepare(s)
    win(s, lot)
    s.login_as("buyer")
    window = s.main.open_payments()
    payment = window.payments[0]
    assert window.complaints[payment.id] is None
    window.pay(payment.id)
    assert window.payments[0].status == PaymentStatus.PAID
    complaint_window = window.open_complaint(payment.id)
    assert complaint_window.existing is None
    complaint_window.send_complaint("Товар не соответствует описанию")
    assert s.main.open_payments().complaints[payment.id].status == ComplaintStatus.UNDER_REVIEW
    complaint_window.send_complaint("Ещё раз")                          # повторная жалоба по той же сделке
    assert "уже подавали жалобу" in complaint_window.error
    s.create_moderator()
    panel = s.main.open_moderator_panel()
    panel.dismiss_complaint(panel.complaints[0].id)
    s.login_as("buyer")
    window = s.main.open_payments()
    complaint = window.complaints[payment.id]
    assert complaint.status == ComplaintStatus.DISMISSED
    assert window.payments[0].status == PaymentStatus.PAID              # оплата остаётся оплаченной
    reopened = window.open_complaint(payment.id)
    assert reopened.existing.id == complaint.id
    assert reopened.decisions[payment.id] == ("dismissed", "жалоба признана необоснованной")
