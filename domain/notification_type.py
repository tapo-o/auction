from enum import Enum


class NotificationType(Enum):
    MODERATION_RESULT = "moderation_result"
    BID_OUTBID = "bid_outbid"
    AUCTION_END = "auction_end"
    PAYMENT = "payment"
    COMPLAINT_DECISION = "complaint_decision"
