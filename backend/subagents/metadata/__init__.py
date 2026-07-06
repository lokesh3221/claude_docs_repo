from __future__ import annotations

import json
import logging
from typing import Optional

from strands import tool

from .. import context as investigation
from .agent import MetadataSubagent

logger = logging.getLogger(__name__)

_subagent: Optional[MetadataSubagent] = None

def _get_subagent() -> MetadataSubagent:
    global _subagent
    if _subagent is None:
        _subagent = MetadataSubagent()
    return _subagent

def _reset_subagent_for_tests() -> None:
    global _subagent
    _subagent = None

@tool
def analyze_service_metadata(
    service_names: list[str],
    time_frame: str,
    incident_description: str,
) -> str:
    ctx = investigation.current()
    session_id = ctx.session_id if ctx is not None else "n/a"

    print(
        f"\n[Subagent] analyze_service_metadata | session={session_id} "
        f"| services={service_names} | time_frame={time_frame}",
        flush=True,
    )

    if ctx is not None:
        try:
            ctx.check_budget()
        except investigation.BudgetExceeded as exc:
            print(f"[Subagent] BUDGET EXCEEDED: {exc}", flush=True)
            ctx.emit_event(
                {
                    "type": "budget-exceeded",
                    "tool": "analyze_service_metadata",
                    "reason": str(exc),
                }
            )
            return json.dumps({"error": "budget_exceeded", "message": str(exc)})

    subagent = _get_subagent()
    task: dict = {
        "service_names": service_names,
        "time_frame": time_frame,
        "incident_description": incident_description,
    }

    if ctx is not None:
        task["session_id"] = ctx.session_id
        ctx.emit_event(
            {
                "type": "tool-start",
                "tool": "analyze_service_metadata",
                "subagent": subagent.name,
                "input": {
                    "service_names": service_names,
                    "time_frame": time_frame,
                    "incident_description": incident_description,
                },
            }
        )

    try:
        result = subagent.run(task)
    except Exception as exc:
        logger.exception("analyze_service_metadata failed")
        print(
            f"[Subagent] INVOCATION FAILED: {type(exc).__name__}: {exc}",
            flush=True,
        )
        if ctx is not None:
            ctx.emit_event(
                {
                    "type": "tool-error",
                    "tool": "analyze_service_metadata",
                    "error": str(exc),
                }
            )
        return json.dumps(
            {"error": "subagent_invocation_failed", "message": str(exc)}
        )

    print(
        f"[Subagent] complete | summary={result.summary[:120]!r} "
        f"| findings={len(result.findings)} "
        f"| is_conclusive={result.is_conclusive} "
        f"| cost_usd=${result.cost_usd:.4f}",
        flush=True,
    )

    if ctx is not None:
        ctx.record(subagent.name, result)
        ctx.emit_event(
            {
                "type": "tool-result",
                "tool": "analyze_service_metadata",
                "subagent": subagent.name,
                "summary": result.summary,
                "is_conclusive": result.is_conclusive,
                "config_context": result.config_context,
                "recommended_log_groups": result.recommended_log_groups,
                "cost_usd": result.cost_usd,
                "session_spent_usd": ctx.spent_usd,
                "session_budget_usd": ctx.budget_usd,
            }
        )

    return result.model_dump_json()

__all__ = [
    "analyze_service_metadata",
    "MetadataSubagent",
    "_get_subagent",
    "_reset_subagent_for_tests",
]
