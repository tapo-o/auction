from datetime import datetime

from domain.rule_violation import RuleViolation
from domain.payment_status import PaymentStatus


class Payment:
    """Связи: аукцион (Auction, сделка), покупатель (User)."""

    def __init__(self, id: int, auction, buyer, amount: float, fee: float,
                 payment_deadline: datetime, status: PaymentStatus = PaymentStatus.PENDING):
        self.id = id
        self.auction = auction
        self.buyer = buyer
        self.amount = amount
        self.fee = fee
        self.payment_deadline = payment_deadline
        self.status = status

    def confirm(self) -> None:
        if self.status != PaymentStatus.PENDING:
            raise RuleViolation("Оплата уже обработана")
        self.status = PaymentStatus.PAID

    def cancel(self) -> None:
        if self.status != PaymentStatus.PENDING:
            raise RuleViolation("Оплата уже обработана")
        self.status = PaymentStatus.CANCELLED

    def seller_amount(self) -> float:
        return round(self.amount - self.fee, 2)
