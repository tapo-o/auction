from enum import Enum


class LotStatus(Enum):
    ON_MODERATION = "on_moderation"
    PUBLISHED = "published"
    REJECTED = "rejected"
    WITHDRAWN = "withdrawn"
    SOLD = "sold"
