from enum import Enum


class ConversationStatus(str, Enum):
    INIT = "INIT"
    RESEARCHING_GUEST = "RESEARCHING_GUEST"
    EVALUATING_PRIORITY = "EVALUATING_PRIORITY"
    CHECKING_AVAILABILITY = "CHECKING_AVAILABILITY"
    NEGOTIATING_TIME = "NEGOTIATING_TIME"
    WAITING_FOR_OWNER_APPROVAL = "WAITING_FOR_OWNER_APPROVAL"
    CONFIRMED = "CONFIRMED"
    REJECTED = "REJECTED"
    REGRET_SENT = "REGRET_SENT"
    FAILED = "FAILED"
    TIMEOUT = "TIMEOUT"
    CANCELLED = "CANCELLED"


class Channel(str, Enum):
    VOICE = "voice"
    WEB = "web"
    EMAIL = "email"


class Priority(str, Enum):
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"
    BLOCKED = "blocked"


class ApprovalAction(str, Enum):
    APPROVE = "approve"
    REJECT = "reject"
