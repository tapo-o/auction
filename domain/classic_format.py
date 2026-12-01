from domain.auction_format import AuctionFormat


class ClassicFormat(AuctionFormat):
    """Аукцион на повышение цены: ставка не меньше текущей цены плюс шаг; побеждает наибольшая ставка."""

    def __init__(self):
        # атрибут «name» с диаграммы совпадает по имени с методом name(), поэтому хранится как _name
        self._name = "classic"

    def name(self) -> str:
        return self._name

    def on_opening(self, auction) -> None:
        auction.current_price = auction.lot.start_price

    def check_bid(self, auction, amount: float) -> bool:
        return amount >= auction.current_price + auction.lot.bid_step

    def determine_winner(self, auction):
        if not auction.bids:
            return None
        reserve = auction.lot.reserve_price
        if reserve is not None and auction.current_price < reserve:
            return None
        return auction.get_leader()
