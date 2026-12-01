from domain.rule_violation import RuleViolation
from domain.role import Role
from ui.access_denied import AccessDenied


class PaymentWindow:
    def __init__(self, payment_controller, user_session, complaint):
        self.selected_payment_id = None
        self.payments: list = []
        self.complaints: dict = {}   # payment_id -> последняя жалоба по сделке (для статуса в таблице)
        self.error = ""
        self.controller = payment_controller
        self.user_session = user_session
        self.complaint = complaint

    def _open(self):
        user = self.user_session.current_user
        if user is None or user.role != Role.BUYER:
            raise AccessDenied("Окно доступно только покупателю")
        self.show_payments(self.controller.buyer_payments(user))
        return self

    def show_payments(self, payments: list) -> None:
        self.payments = payments
        self.complaints = {p.id: self.complaint.controller.complaint_of(p) for p in payments}

    def pay(self, payment_id: int) -> None:
        self.selected_payment_id = payment_id
        if self._own(payment_id) is None:
            self.error = "Это не ваша оплата"
        else:
            try:
                self.controller.pay(payment_id)
            except RuleViolation as error:
                self.error = str(error)
        self.show_payments(self.controller.buyer_payments(self.user_session.current_user))

    def open_complaint(self, payment_id: int):
        """Переход в ComplaintWindow по выбранной сделке (None, если сделка чужая)."""
        self.selected_payment_id = payment_id
        payment = self._own(payment_id)
        if payment is None:
            self.error = "Это не ваша оплата"
            return None
        return self.complaint._open(payment)

    def _own(self, payment_id: int):
        return next((o for o in self.controller.buyer_payments(self.user_session.current_user)
                     if o.id == payment_id), None)
