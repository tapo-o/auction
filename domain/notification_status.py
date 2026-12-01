from enum import Enum


class NotificationStatus(Enum):
    SENT = "sent"
    DELIVERED = "delivered"
    UNDELIVERED = "undelivered"
