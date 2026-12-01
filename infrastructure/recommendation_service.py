from collections import Counter
from datetime import timedelta

from domain.lot_status import LotStatus
from domain.time import now


class RecommendationService:
    """Подборки по истории пользователя: просмотры (вес 1), ставки (вес 2) и покупки (вес 3) определяют
    интересные категории; без истории рекомендуются самые «горячие» лоты (по числу ставок)."""

    def __init__(self, view_storage, lot_storage, auction_storage, payment_storage):
        self.selection_size = 10
        self.hours_until_end = 24
        self.views = view_storage
        self.lots = lot_storage
        self.auctions = auction_storage
        self.purchases = payment_storage

    def recommend(self, user) -> list:
        open = {a.lot.id: a for a in self.auctions.find_open() if a.lot.status == LotStatus.PUBLISHED}
        weight = Counter()
        for view in self.views.find_by_user(user):
            if view.lot is not None:
                weight[view.lot.category.id] += 1
        for auction in open.values():
            if any(s.buyer.id == user.id for s in auction.bids):
                weight[auction.lot.category.id] += 2
        bought = set()
        for payment in self.purchases.find_by_buyer(user):
            weight[payment.auction.lot.category.id] += 3
            bought.add(payment.auction.lot.id)
        candidates = [a for a in open.values()
                     if a.lot.seller.id != user.id and a.lot.id not in bought
                     and not any(s.buyer.id == user.id for s in a.bids)]
        if weight:
            candidates = [a for a in candidates if a.lot.category.id in weight]
            candidates.sort(key=lambda a: (-weight[a.lot.category.id], a.end_time))
        else:
            candidates.sort(key=lambda a: (-len(a.bids), a.end_time))
        return [a.lot for a in candidates[:self.selection_size]]

    def ending_soon(self) -> list:
        bound = now() + timedelta(hours=self.hours_until_end)
        suitable = [a for a in self.auctions.find_open()
                      if a.lot.status == LotStatus.PUBLISHED and now() < a.end_time <= bound]
        suitable.sort(key=lambda a: a.end_time)
        return suitable[:self.selection_size]
