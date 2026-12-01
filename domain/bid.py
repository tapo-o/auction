from datetime import datetime


class Bid:
    """«data». Покупатель – связь."""

    def __init__(self, buyer, amount: float, time: datetime):
        self.buyer = buyer
        self.amount = amount
        self.time = time
