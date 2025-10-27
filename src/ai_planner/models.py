"""Data models for the personal finance planning assistant."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime
from enum import Enum
from typing import List, Optional


class RiskTolerance(str, Enum):
    """Enumerates supported risk tolerance bands."""

    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


@dataclass
class FinancialGoal:
    """Represents a user-defined medium or long-term goal."""

    name: str
    target_amount: float
    target_date: date
    priority: int = 3
    notes: str | None = None


@dataclass
class CashFlowRecord:
    """Stores a single cash flow entry for budgeting analysis."""

    timestamp: datetime
    category: str
    amount: float
    direction: str  # "in" for income, "out" for expense
    description: str | None = None


@dataclass
class UserProfile:
    """Captures persistent information about the user."""

    name: str
    age: Optional[int] = None
    currency: str = "JPY"
    monthly_income: Optional[float] = None
    monthly_expenses: Optional[float] = None
    emergency_reserve_months: Optional[float] = None
    risk_tolerance: RiskTolerance = RiskTolerance.MEDIUM
    goals: List[FinancialGoal] = field(default_factory=list)
    cash_flow: List[CashFlowRecord] = field(default_factory=list)
    notes: str | None = None


@dataclass
class ConversationTurn:
    """One exchange in the chat timeline."""

    role: str
    content: str
    timestamp: datetime = field(default_factory=datetime.utcnow)


@dataclass
class PlannerState:
    """Holds the full chat context for the assistant."""

    profile: UserProfile
    turns: List[ConversationTurn] = field(default_factory=list)
    last_model: Optional[str] = None

    def append_turn(self, role: str, content: str) -> None:
        """Convenience helper to add a conversation turn."""

        self.turns.append(ConversationTurn(role=role, content=content))
