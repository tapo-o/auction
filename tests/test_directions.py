"""Направления развития подключаются только Сборщиком; базовые классы не меняются."""
from datetime import timedelta

from controllers.auto_bid_controller import AutoBidController
from controllers.auction_controller import AuctionController
from domain.role import Role
from domain.auction_status import AuctionStatus
from domain.payment_status import PaymentStatus
from tests.conftest import System
from domain.time import now
import infrastructure.scheduler as module_scheduler


def lot_with_auction(s, format=None, **form):
    s.register("seller", Role.SELLER)
    if format:
        s.login_as("seller")
        s.main.open_my_lots().choose_format(format)
    lot = s.put_up_lot("seller", **form)
    if format:
        s.main.open_my_lots().choose_format(format)
    return lot


def test_base_program_without_directions(base):
    assert type(base.auction_controller) is AuctionController
    assert not hasattr(base.main, "open_recommendations")


def test_auto_bid_outbids_competitors_until_max_amount(full):
    s = full
    assert isinstance(s.auction_controller, AutoBidController)
    s.register("seller", Role.SELLER)
    lot = s.put_up_lot("seller")
    s.publish(lot)
    a = s.register("buyer_a", Role.BUYER)
    b = s.register("buyer_b", Role.BUYER)
    s.login_as("buyer_b")
    window = s.main.open_catalog().open_lot(lot.id)
    window.set_limit(400)
    assert not window.error
    assert window.current_price == 300 or window.current_price == 320   # покупатель b сразу становится лидером
    s.login_as("buyer_a")
    window_a = s.main.open_catalog().open_lot(lot.id)
    price = s.auction_storage.find_by_lot(lot).current_price
    window_a.enter_bid(price + 20)
    auction = s.auction_storage.find_by_lot(lot)
    assert auction.get_leader().login == "buyer_b" and auction.current_price == price + 40
    window_a.enter_bid(400)       # a доходит до лимита b – автоставка уже не может перебить
    auction = s.auction_storage.find_by_lot(lot)
    assert auction.get_leader().login == "buyer_a" and auction.current_price == 400
    s.login_as("buyer_b")
    assert s.main.open_notifications().unconfirmed_count >= 1


def test_max_amount_below_allowed_rejected(full):
    s = full
    s.register("seller", Role.SELLER)
    lot = s.put_up_lot("seller")
    s.publish(lot)
    s.register("buyer_b", Role.BUYER)
    window = s.main.open_catalog().open_lot(lot.id)
    window.set_limit(310)
    assert "не меньше" in window.error


def test_dutch_auction(full, monkeypatch):
    s = full
    lot = lot_with_auction(s, "dutch", start_price="100", bid_step="10")
    s.publish(lot)
    auction = s.auction_storage.find_by_lot(lot)
    assert auction.format.name() == "dutch" and auction.current_price == 100
    s.format = auction.format
    auction.format.on_timer(auction.id)
    assert s.auction_storage.find(auction.id).current_price == 90
    s.register("buyer", Role.BUYER)
    window = s.main.open_catalog().open_lot(lot.id)
    window.enter_bid(100)
    assert "меньше допустимой" in window.error or "minimum" in window.error
    window.error = ""
    window.enter_bid(90)
    assert not window.error
    auction.format.on_timer(auction.id)          # на следующей проверке первая ставка закрывает торги
    result = s.auction_storage.find(auction.id)
    assert result.status == AuctionStatus.FINISHED
    assert s.payment_storage.find_by_buyer(s.user_storage.find_by_login("buyer"))[0].amount == 90


def test_buy_now(full):
    s = full
    lot = lot_with_auction(s, "buy_now", start_price="500", bid_step="10")
    s.publish(lot)
    auction = s.auction_storage.find_by_lot(lot)
    assert auction.format.name() == "buy_now" and auction.current_price == 500
    s.register("buyer_a", Role.BUYER)
    s.register("buyer_b", Role.BUYER)
    s.login_as("buyer_a")
    window = s.main.open_catalog().open_lot(lot.id)
    window.enter_bid(500)
    assert not window.error
    s.login_as("buyer_b")
    window_b = s.main.open_catalog().open_lot(lot.id)
    window_b.enter_bid(500)
    assert window_b.error
    s.auction_controller.on_timer(auction.id)
    assert s.payment_storage.find_by_buyer(s.user_storage.find_by_login("buyer_a"))[0].status == PaymentStatus.PENDING


def test_recommendations(full):
    s = full
    s.register("seller", Role.SELLER)
    first = s.put_up_lot("seller", name="Камера", category="1")
    second = s.put_up_lot("seller", name="Объектив", category="1")
    third = s.put_up_lot("seller", name="Куртка", category="2")
    for l in (first, second, third):
        s.publish(l)
    s.register("buyer", Role.BUYER)
    window = s.main.open_catalog()
    window.open_lot(first.id)
    rec = s.main.open_recommendations()
    names = [l.name for l in rec.recommended]
    assert "Объектив" in names and "Куртка" not in names
    assert len(rec.ending_soon) == 3         # все три заканчиваются в пределах суток
    assert len(s.view_storage.find_by_user(s.user_session.current_user)) == 1
    assert ("Рекомендации", "/recommendations") in s.main._items()
