from abc import ABC, abstractmethod


class TimerHandler(ABC):
    """«интерфейс»"""

    @abstractmethod
    def on_timer(self, id: int) -> None: ...
