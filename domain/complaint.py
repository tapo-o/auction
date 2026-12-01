from domain.rule_violation import RuleViolation
from domain.complaint_status import ComplaintStatus


class Complaint:
    """Связи: автор (User), оплата (сделка, по которой подана жалоба)."""

    def __init__(self, id: int, author, payment, text: str,
                 status: ComplaintStatus = ComplaintStatus.UNDER_REVIEW, decision: str | None = None):
        self.id = id
        self.author = author
        self.payment = payment
        self.text = text
        self.status = status
        self.decision = decision

    def uphold(self, decision: str) -> None:
        if self.status != ComplaintStatus.UNDER_REVIEW:
            raise RuleViolation("Жалоба уже рассмотрена")
        self.status = ComplaintStatus.UPHELD
        self.decision = decision

    def reject(self) -> None:
        if self.status != ComplaintStatus.UNDER_REVIEW:
            raise RuleViolation("Жалоба уже рассмотрена")
        self.status = ComplaintStatus.DISMISSED
        self.decision = "жалоба признана необоснованной"
