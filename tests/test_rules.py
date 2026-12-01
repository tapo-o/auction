"""Модульные тесты методов с правилами: Auction.check_bid(), Auction.close(), Payment.seller_amount(),
Notification.can_retry()."""
from datetime import timedelta

import pytest

from domain.auction import Auction
from domain.classic_format import ClassicFormat
from domain.lot import Lot
from domain.category import Category
from domain.payment import Payment
from domain.rule_violation import RuleViolation
from domain.user import User
from domain.role import Role
from domain.auction_status import AuctionStatus
from domain.notification_type import NotificationType
from domain.bid import Bid
from domain.notification import Notification
from domain.time import now


def user(id, role=Role.BUYER):
    return User(id, f"п{id}", "k", f"л{id}", "password123", 0, role)


def auction(reserve=None, minutes=60):
    lot = Lot(1, user(100, Role.SELLER), Category(1, "К"), "Лот", "Описание", [], 300, 20, reserve,
              now() + timedelta(minutes=minutes))
    a = Auction(1, lot, ClassicFormat(), 300, lot.end_time)
    return a


def test_bid_not_less_price_plus_step():
    a = auction()
    assert not a.check_bid(319)
    assert a.check_bid(320)
    a.add_bid(Bid(user(1), 320, now()))
    assert a.current_price == 320
    assert not a.check_bid(339) and a.check_bid(340)


def test_bids_not_accepted_after_closing_and_after_time():
    a = auction()
    a.close()
    assert not a.check_bid(1000)
    assert not auction(minutes=-1).check_bid(1000)


def test_close_without_bids():
    a = auction()
    assert a.close() is None
    assert a.status == AuctionStatus.FAILED


def test_close_wins_highest_bid():
    a = auction()
    first, second = user(1), user(2)
    a.add_bid(Bid(first, 320, now()))
    a.add_bid(Bid(second, 340, now()))
    assert a.get_leader() is second
    assert a.close() is second
    assert a.status == AuctionStatus.FINISHED
    with pytest.raises(RuleViolation):
        a.close()


def test_reserve_price_not_reached():
    a = auction(reserve=500)
    a.add_bid(Bid(user(1), 320, now()))
    assert a.close() is None
    assert a.status == AuctionStatus.FAILED


def test_amount_seller_for_minus_fee():
    a = auction()
    payment = Payment(1, a, user(1), 1000, 50, now())
    assert payment.seller_amount() == 950


def test_can_retry_while_less_three_sends():
    u = Notification(user(1), NotificationType.BID_OUTBID)
    results = []
    for _ in range(3):
        u.mark_send()
        results.append(u.can_retry())
    assert results == [True, True, False]
