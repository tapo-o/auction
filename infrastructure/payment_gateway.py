import logging

_log = logging.getLogger("PaymentGateway")


class PaymentGateway:
    """Заглушка внешнего платёжного сервиса (лабораторная работа №2): charge() всегда успешно, все операции
    записываются в журнал. Подключение настоящего сервиса меняет только этот класс."""

    def __init__(self, address_service: str = "", access_key: str = ""):
        self.address_service = address_service
        self.access_key = access_key
        self.log: list[str] = []

    def charge(self, payer, amount: float) -> bool:
        self._write(f"списание {amount} с пользователя {payer.login}")
        return True

    def transfer(self, recipient, amount: float) -> None:
        self._write(f"перевод {amount} пользователю {recipient.login}")

    def _write(self, operation: str) -> None:
        self.log.append(operation)
        _log.info(operation)
