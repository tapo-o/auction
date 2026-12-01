from abc import ABC, abstractmethod


class AuctionFormat(ABC):
    """«интерфейс»"""

    @abstractmethod
    def name(self) -> str: ...

    @abstractmethod
    def on_opening(self, auction) -> None: ...

    @abstractmethod
    def check_bid(self, auction, amount: float) -> bool: ...

    @abstractmethod
    def determine_winner(self, auction): ...
