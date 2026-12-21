"""Frozen API contract (PRD §4 plus approved additions)."""
from enum import Enum


class _E(str, Enum):
    def __str__(self) -> str:
        return self.value


class Role(_E):
    MANAGER = "MANAGER"
    DRH = "DRH"
    RECRUITER = "RECRUITER"
    INTERNAL_EVALUATOR = "INTERNAL_EVALUATOR"
    OPERATIONAL_EVALUATOR = "OPERATIONAL_EVALUATOR"
    ADMIN = "ADMIN"
    CANDIDATE = "CANDIDATE"


class RequestReason(_E):
    DEPARTURE = "DEPARTURE"
    CREATION = "CREATION"
    WORKLOAD = "WORKLOAD"


class RequestStatus(_E):
    DRAFT = "DRAFT"
    SUBMITTED = "SUBMITTED"
    NEEDS_CLARIFICATION = "NEEDS_CLARIFICATION"
    APPROVED = "APPROVED"
    REFUSED = "REFUSED"


class OfferStatus(_E):
    DRAFT = "DRAFT"
    STRATEGY_PENDING = "STRATEGY_PENDING"
    OPEN = "OPEN"
    CLOSED = "CLOSED"


class StrategyStatus(_E):
    PROPOSED = "PROPOSED"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"


class SearchChannel(_E):
    INTERNAL = "INTERNAL"
    JOBBOARD = "JOBBOARD"
    NETWORK = "NETWORK"
    AGENCY = "AGENCY"


class GridStatus(_E):
    PROPOSED = "PROPOSED"
    FROZEN = "FROZEN"


class CriterionCategory(_E):
    TECH = "TECH"
    REASONING = "REASONING"
    SOFT = "SOFT"
    MUST_HAVE = "MUST_HAVE"


class ApplicationStatus(_E):
    RECEIVED = "RECEIVED"
    PRESELECTED = "PRESELECTED"
    REJECTED = "REJECTED"
    INTERVIEW_SCHEDULED = "INTERVIEW_SCHEDULED"
    EVALUATED = "EVALUATED"
    COMPLEMENT_REQUESTED = "COMPLEMENT_REQUESTED"
    FINAL_SELECTED = "FINAL_SELECTED"
    FINAL_NOT_SELECTED = "FINAL_NOT_SELECTED"


class DocumentType(_E):
    CV = "CV"
    COVER_LETTER = "COVER_LETTER"
    DIPLOMA = "DIPLOMA"
    OTHER = "OTHER"


class InterviewType(_E):
    HR = "HR"
    TECHNICAL = "TECHNICAL"
    PRACTICAL_TEST = "PRACTICAL_TEST"
    MANAGER = "MANAGER"


class InterviewStatus(_E):
    PROPOSED = "PROPOSED"
    CONFIRMED = "CONFIRMED"
    RESCHEDULE_REQUESTED = "RESCHEDULE_REQUESTED"
    CANCELLED_EVALUATOR = "CANCELLED_EVALUATOR"
    RESCHEDULED = "RESCHEDULED"
    COMPLETED = "COMPLETED"


class EvaluatorAssignmentStatus(_E):
    ASSIGNED = "ASSIGNED"
    DECLINED = "DECLINED"
    COMPLETED = "COMPLETED"


class Recommendation(_E):
    STRONG_YES = "STRONG_YES"
    YES = "YES"
    MAYBE = "MAYBE"
    NO = "NO"


class FinalVote(_E):
    PENDING = "PENDING"
    APPROVE = "APPROVE"
    REJECT = "REJECT"
    REQUEST_COMPLEMENT = "REQUEST_COMPLEMENT"


class FinalOutcome(_E):
    PENDING = "PENDING"
    SELECTED = "SELECTED"
    NOT_SELECTED = "NOT_SELECTED"
    COMPLEMENT = "COMPLEMENT"


# Approved addition (business rule: divergence must be deterministic)
class ManagerStance(_E):
    FAVORABLE = "FAVORABLE"
    RESERVED = "RESERVED"
    UNFAVORABLE = "UNFAVORABLE"


# Calendly integration addendum (PRD §9)
class CalendarProvider(_E):
    CALENDLY = "CALENDLY"


class CalendarIntegrationStatus(_E):
    CONNECTED = "CONNECTED"
    REAUTH_REQUIRED = "REAUTH_REQUIRED"
    DISCONNECTED = "DISCONNECTED"
    ERROR = "ERROR"


class EvaluationStatus(_E):
    ASSIGNED = "ASSIGNED"
    DRAFT = "DRAFT"
    SUBMITTED = "SUBMITTED"
    DECLINED = "DECLINED"
