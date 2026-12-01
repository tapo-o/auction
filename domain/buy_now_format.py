from domain.auction_format import AuctionFormat


class BuyNowFormat(AuctionFormat):
    """Фиксированная цена: buyout_price (0 – стартовая цена лота). Первая ставка по этой цене выигрывает;
    после неё новые ставки не принимаются."""

    def __init__(self, buyout_price: float = 0):
        self._name = "buy_now"
        self.buyout_price = buyout_price

    def name(self) -> str:
        return self._name

    def on_opening(self, auction) -> None:
        auction.current_price = self.buyout_price or auction.lot.start_price

    def check_bid(self, auction, amount: float) -> bool:
        return not auction.bids and amount == auction.current_price

    def determine_winner(self, auction):
        return auction.get_leader() if auction.bids else None
