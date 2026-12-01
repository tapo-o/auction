from domain.rule_violation import RuleViolation
from domain.role import Role
from ui.access_denied import AccessDenied


class LoginWindow:
    """Вход и регистрация. После успеха показывается MainWindow."""

    def __init__(self, user_controller, main):
        self.login = ""
        self.password = ""
        self.error = ""
        self.error_form = "login"   # в какой карточке показывать ошибку: "login" или "register"
        self.controller = user_controller
        self.main = main

    def log_in(self, login: str, password: str):
        self.login = login
        self.error_form = "login"
        try:
            self.controller.log_in(login, password)
        except RuleViolation as error:
            self.show_error(str(error))
            return None
        self.password = ""
        return self.main.show()

    def register(self, full_name: str, contact_data: str, login: str, password: str, role: Role):
        self.login = login
        self.error_form = "register"
        try:
            self.controller.register(full_name, contact_data, login, password, role)
        except RuleViolation as error:
            self.show_error(str(error))
            return None
        self.password = ""
        return self.main.show()

    def show_error(self, text: str) -> None:
        self.error = text
