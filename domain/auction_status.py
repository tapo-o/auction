from enum import Enum


class AuctionStatus(Enum):
    OPEN = "open"
    FINISHED = "finished"
    FAILED = "failed"
