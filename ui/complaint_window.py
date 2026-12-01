from domain.rule_violation import RuleViolation


class ComplaintWindow:
    def __init__(self, complaint_controller, user_session):
        self.payment_id = 0
        self.text = ""
        self.payment = None
        self.existing = None      # жалоба автора по этой сделке, если уже подана
        self.decision_status = ""   # статус жалобы, устанавливается контроллером перед show_decision
        self.decisions: dict = {}     # payment_id -> (статус, текст решения модератора)
        self.error = ""
        self.message = ""
        self.controller = complaint_controller
        self.user_session = user_session
        self._opened: dict = {}   # (ид сессии, ид оплаты) -> Payment
        self.controller.windows.append(self)

    def _open(self, payment):
        self.payment_id = payment.id
        self.payment = payment
        self._opened[(self.user_session.id, payment.id)] = payment
        self._load_existing()
        return self

    def _load_existing(self) -> None:
        """Подгружает уже поданную жалобу и её решение из хранилища (решение видно и после перезапуска)."""
        self.existing = self.controller.complaint_of(self.payment)
        if self.existing is not None and self.existing.decision:
            self.decisions[self.payment_id] = (self.existing.status.value, self.existing.decision)

    def _restore(self, payment_id: int) -> bool:
        payment = self._opened.get((self.user_session.id, payment_id))
        if payment is None:
            return False
        self._open(payment)
        return True

    def send_complaint(self, text: str) -> None:
        self.text = text
        try:
            self.controller.file_complaint(self.user_session.current_user, self.payment, text)
        except RuleViolation as error:
            self.error = str(error)
            return
        self.text = ""
        self.message = "Жалоба отправлена модератору"
        self._load_existing()

    def show_decision(self, text: str) -> None:
        self.decisions[self.payment_id] = (self.decision_status, text)
