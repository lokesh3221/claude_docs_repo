from __future__ import annotations

from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass, field
from typing import Any, Callable, Iterator, Optional

from .base import RecordableResult

class BudgetExceeded(Exception):
    pass

Emitter = Callable[[dict], None]

@dataclass
class InvestigationContext:
    session_id: str
    budget_usd: float
    spent_usd: float = 0.0
    findings: list[dict] = field(default_factory=list)
    calls: list[dict] = field(default_factory=list)
    emit: Optional[Emitter] = None

    def check_budget(self) -> None:
        if self.budget_usd > 0 and self.spent_usd >= self.budget_usd:
            raise BudgetExceeded(
                f"Session budget ${self.budget_usd:.2f} exhausted "
                f"(already spent ${self.spent_usd:.4f})."
            )

    def record(self, subagent_name: str, result: RecordableResult) -> None:
        cost = float(result.cost_usd or 0.0)
        self.spent_usd += cost
        if result.findings:
            self.findings.extend(result.findings)
        self.calls.append(
            {"subagent": subagent_name, "cost_usd": cost, "summary": result.summary}
        )

    def emit_event(self, event: dict[str, Any]) -> None:
        if self.emit is not None:
            self.emit(event)

_current: ContextVar[Optional[InvestigationContext]] = ContextVar(
    "rca_investigation_context", default=None
)

def current() -> Optional[InvestigationContext]:
    return _current.get()

@contextmanager
def use(ctx: InvestigationContext) -> Iterator[InvestigationContext]:
    token = _current.set(ctx)
    try:
        yield ctx
    finally:
        _current.reset(token)
