from enum import Enum


class ComplaintStatus(Enum):
    UNDER_REVIEW = "under_review"
    UPHELD = "upheld"
    DISMISSED = "dismissed"
