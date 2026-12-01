class AutoBid:
    """«data». Связи: покупатель, аукцион."""

    def __init__(self, buyer, auction, max_amount):
        self.buyer = buyer
        self.auction = auction
        self.max_amount = max_amount
