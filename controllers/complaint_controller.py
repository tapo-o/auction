from domain.complaint import Complaint
from domain.role import Role
from domain.rule_violation import RuleViolation
from domain.payment import Payment
from domain.notification_type import NotificationType


class ComplaintController:
    def __init__(self, complaint_storage, lot_controller, user_controller, notification_service):
        self.max_text_length = 2000
        self.storage = complaint_storage
        self.lots = lot_controller
        self.users = user_controller
        self.service = notification_service
        self.windows: list = []  # окна жалобы, которым контроллер сообщает решение модератора

    def file_complaint(self, author, payment: Payment, text: str) -> None:
        if payment is None:
            raise RuleViolation("Сделка не найдена")
        participants = {payment.buyer.id, payment.auction.lot.seller.id}
        if author is None or author.id not in participants:
            raise RuleViolation("Жалобу может подать только участник сделки")
        text = (text or "").strip()
        if not text:
            raise RuleViolation("Опишите суть жалобы")
        if len(text) > self.max_text_length:
            raise RuleViolation(f"Текст жалобы не длиннее {self.max_text_length} символов")
        if any(c.author.id == author.id for c in self.storage.find_by_payment(payment)):
            raise RuleViolation("По этой сделке вы уже подавали жалобу")
        self.storage.add(Complaint(0, author, payment, text))

    def complaint_of(self, payment):
        """Последняя жалоба по сделке (None, если жалоб не было) – для статуса в окне оплат и в окне жалобы."""
        complaints = self.storage.find_by_payment(payment)
        return complaints[0] if complaints else None

    def unreviewed(self) -> list:
        return self.storage.find_unreviewed()

    def block_violator(self, complaint_id: int) -> None:
        complaint = self._find(complaint_id)
        violator = self._other_party(complaint)
        self.users.block(violator)
        if violator.role == Role.SELLER:
            self.lots.withdraw_seller_lots(violator)   # лоты заблокированного продавца снимаются с торгов
        complaint.uphold("продавец заблокирован, его лоты сняты с торгов" if violator.role == Role.SELLER
                         else "покупатель заблокирован")
        self._finalize(complaint)

    def withdraw_lot(self, complaint_id: int) -> None:
        complaint = self._find(complaint_id)
        self.lots.withdraw(complaint.payment.auction.lot)
        complaint.uphold("лот снят с публикации")
        self._finalize(complaint)

    def reject(self, complaint_id: int) -> None:
        complaint = self._find(complaint_id)
        complaint.reject()
        self._finalize(complaint)

    def _find(self, complaint_id: int) -> Complaint:
        complaint = self.storage.find(complaint_id)
        if complaint is None:
            raise RuleViolation("Жалоба не найдена")
        return complaint

    @staticmethod
    def _other_party(complaint: Complaint):
        buyer, seller = complaint.payment.buyer, complaint.payment.auction.lot.seller
        return seller if complaint.author.id == buyer.id else buyer

    def _finalize(self, complaint: Complaint) -> None:
        """Сохраняет решение, показывает его в окне и уведомляет обе стороны сделки."""
        self.storage.add(complaint)
        for window in self.windows:
            window.payment_id = complaint.payment.id
            window.decision_status = complaint.status.value
            window.show_decision(complaint.decision)
        for party in (complaint.author, self._other_party(complaint)):
            self.service.notify(party, NotificationType.COMPLAINT_DECISION,
                                f"По жалобе по сделке «{complaint.payment.auction.lot.name}» принято решение: {complaint.decision}")
