from domain.rule_violation import RuleViolation
from domain.role import Role
from ui.access_denied import AccessDenied


class ModeratorPanel:
    def __init__(self, lot_controller, complaint_controller, user_session):
        self.open_tab = "lots"
        self.lots: list = []
        self.complaints: list = []
        self.error = ""
        self.lot_controller = lot_controller
        self.complaint_controller = complaint_controller
        self.user_session = user_session

    def _open(self):
        self._check_role()
        self.show_queue(self.lot_controller.lots_on_moderation(), self.complaint_controller.unreviewed())
        return self

    def show_queue(self, lots: list, complaints: list) -> None:
        self.lots = lots
        self.complaints = complaints

    def approve_lot(self, lot_id: int) -> None:
        self._execute(lambda: self.lot_controller.approve(lot_id))

    def reject_lot(self, lot_id: int, comment: str) -> None:
        self._execute(lambda: self.lot_controller.reject(lot_id, comment))

    def block_user(self, complaint_id: int) -> None:
        self._execute(lambda: self.complaint_controller.block_violator(complaint_id))

    def withdraw_lot(self, complaint_id: int) -> None:
        self._execute(lambda: self.complaint_controller.withdraw_lot(complaint_id))

    def dismiss_complaint(self, complaint_id: int) -> None:
        self._execute(lambda: self.complaint_controller.reject(complaint_id))

    def _check_role(self) -> None:
        user = self.user_session.current_user
        if user is None or user.role != Role.MODERATOR:
            raise AccessDenied("Окно доступно только модератору")

    def _execute(self, action) -> None:
        self._check_role()
        try:
            action()
        except RuleViolation as error:
            self.error = str(error)
        self.show_queue(self.lot_controller.lots_on_moderation(), self.complaint_controller.unreviewed())
