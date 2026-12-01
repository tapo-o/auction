"""Сценарий с рисунка 5: от AuctionWindow.enter_bid() до подтверждения уведомления прежним лидером."""
from domain.role import Role
from domain.notification_status import NotificationStatus
from domain.notification_type import NotificationType


def test_bid_outbids_leader_and_leader_confirms_notification(base):
    s = base
    s.register("seller", Role.SELLER)
    lot = s.put_up_lot("seller")
    s.publish(lot)
    first = s.register("first", Role.BUYER)
    second = s.register("second", Role.BUYER)

    # первый покупатель открывает лот и делает ставку
    s.login_as("first")
    auction_window = s.main.open_catalog().open_lot(lot.id)
    assert auction_window.current_price == 300
    auction_window.enter_bid(320)
    assert auction_window.current_price == 320 and not auction_window.error

    # слишком маленькая ставка второго отклоняется сообщением в окне
    s.login_as("second")
    auction_window = s.main.open_catalog().open_lot(lot.id)
    auction_window.enter_bid(330)
    assert "меньше допустимой" in auction_window.error
    assert auction_window.auction.current_price == 320

    # корректная ставка второго: цена обновляется, прежний лидер получает уведомление
    auction_window.error = ""
    auction_window.enter_bid(340)
    assert auction_window.current_price == 340 and not auction_window.error

    s.login_as("first")
    window = s.main.open_notifications()
    assert len(window.notifications) == 1
    notification = window.notifications[0]
    assert notification.kind == NotificationType.BID_OUTBID
    assert notification.status == NotificationStatus.SENT and window.unconfirmed_count == 1
    window.confirm_receipt(notification.id)
    assert window.unconfirmed_count == 0
    confirmed = window.notifications[0]
    assert confirmed.status == NotificationStatus.DELIVERED and confirmed.confirmed_at is not None

    # у второго (лидера) уведомлений о перебитии нет
    s.login_as("second")
    assert s.main.open_notifications().notifications == []
