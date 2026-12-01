from datetime import timedelta

from infrastructure.timer_handler import TimerHandler
from domain.payment import Payment
from domain.rule_violation import RuleViolation
from domain.payment_status import PaymentStatus
from domain.notification_type import NotificationType
from domain.time import now


class PaymentController(TimerHandler):
    def __init__(self, payment_storage, lot_storage, payment_gateway, notification_service, scheduler,
                 user_controller, fee_percent: float):
        self.payment_deadline_hours = 48
        self.fee_percent = fee_percent
        self.storage = payment_storage
        self.lots = lot_storage
        self.gateway = payment_gateway
        self.service = notification_service
        self.scheduler = scheduler
        self.users = user_controller

    def create_payment(self, auction, winner) -> None:
        amount = auction.current_price
        fee = round(amount * self.fee_percent / 100, 2)
        payment = Payment(0, auction, winner, amount, fee, now() + timedelta(hours=self.payment_deadline_hours))
        self.storage.add(payment)
        self.scheduler.schedule(payment.payment_deadline, self, payment.id)
        self.service.notify(winner, NotificationType.AUCTION_END,
                            f"Вы выиграли лот «{auction.lot.name}». Оплатите до {payment.payment_deadline:%d.%m %H:%M}")

    def buyer_payments(self, buyer) -> list:
        return self.storage.find_by_buyer(buyer)

    def pay(self, payment_id: int) -> None:
        payment = self.storage.find(payment_id)
        if payment is None:
            raise RuleViolation("Оплата не найдена")
        if payment.status != PaymentStatus.PENDING:
            raise RuleViolation("Оплата уже обработана")
        buyer = payment.buyer
        lot = payment.auction.lot
        seller = lot.seller
        if not self.gateway.charge(buyer, payment.amount):
            raise RuleViolation("Платёж не прошёл. Попробуйте ещё раз")
        payment.confirm()
        self.storage.add(payment)
        self.gateway.transfer(seller, payment.seller_amount())
        lot.mark_sold()
        self.lots.add(lot)
        self.users.refresh_rating(seller, +1)
        self.users.refresh_rating(buyer, +1)
        self.service.notify(seller, NotificationType.PAYMENT,
                            f"Покупатель оплатил лот «{lot.name}»: {payment.amount:g} руб.")

    def on_timer(self, id: int) -> None:
        payment = self.storage.find(id)
        if payment is None or payment.status != PaymentStatus.PENDING:
            return  # событие уже обработано
        payment.cancel()
        self.storage.add(payment)
        self.users.refresh_rating(payment.buyer, -1)
        self.service.notify(payment.auction.lot.seller, NotificationType.PAYMENT,
                            f"Сделка по лоту «{payment.auction.lot.name}» аннулирована: покупатель не оплатил в срок")
