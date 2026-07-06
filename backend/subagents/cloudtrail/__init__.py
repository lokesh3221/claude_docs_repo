from __future__ import annotations

import json
import logging
from typing import Optional

from strands import tool

from .. import context as investigation
from .agent import CloudTrailSubagent

logger = logging.getLogger(__name__)

_subagent: Optional[CloudTrailSubagent] = None

def _get_subagent() -> CloudTrailSubagent:
    global _subagent
    if _subagent is None:
        _subagent = CloudTrailSubagent()
    return _subagent

def _reset_subagent_for_tests() -> None:
    global _subagent
    _subagent = None

@tool
def analyze_cloudtrail(
    service_names: list[str],
    time_frame: str,
    incident_description: str,
    role_arns: Optional[list[str]] = None,
    trace_key_hints: Optional[list[dict]] = None,
) -> str:
    ctx = investigation.current()
    session_id = ctx.session_id if ctx is not None else "n/a"

    print(
        f"\n[Subagent] analyze_cloudtrail | session={session_id} "
        f"services={service_names} time_frame={time_frame} "
        f"role_arns={'yes' if role_arns else 'no'} "
        f"trace_hints={len(trace_key_hints) if trace_key_hints else 0}",
        flush=True,
    )

    if ctx is not None:
        try:
            ctx.check_budget()
        except investigation.BudgetExceeded as exc:
            print(f"[Subagent] BUDGET EXCEEDED: {exc}", flush=True)
            ctx.emit_event(
                {"type": "budget-exceeded", "tool": "analyze_cloudtrail", "reason": str(exc)}
            )
            return json.dumps({"error": "budget_exceeded", "message": str(exc)})

    subagent = _get_subagent()
    task: dict = {
        "service_names": service_names,
        "time_frame": time_frame,
        "incident_description": incident_description,
        "role_arns": role_arns or [],
        "trace_key_hints": trace_key_hints or [],
    }

    if ctx is not None:
        task["session_id"] = ctx.session_id
        ctx.emit_event(
            {
                "type": "tool-start",
                "tool": "analyze_cloudtrail",
                "subagent": subagent.name,
                "input": {
                    "service_names": service_names,
                    "time_frame": time_frame,
                    "has_role_arns": bool(role_arns),
                    "trace_hint_count": len(trace_key_hints) if trace_key_hints else 0,
                },
            }
        )

    try:
        result = subagent.run(task)
    except Exception as exc:
        logger.exception("analyze_cloudtrail failed")
        print(f"[Subagent] INVOCATION FAILED: {type(exc).__name__}: {exc}", flush=True)
        if ctx is not None:
            ctx.emit_event(
                {"type": "tool-error", "tool": "analyze_cloudtrail", "error": str(exc)}
            )
        return json.dumps({"error": "subagent_invocation_failed", "message": str(exc)})

    print(
        f"[Subagent] complete | summary={result.summary[:120]!r} "
        f"changes={len(result.changes_detected)} "
        f"cross_calls={len(result.cross_service_calls)} "
        f"trace_keys={len(result.trace_keys_found)} "
        f"cost_usd=${result.cost_usd:.4f}",
        flush=True,
    )

    if ctx is not None:
        ctx.record(subagent.name, result)
        ctx.emit_event(
            {
                "type": "tool-result",
                "tool": "analyze_cloudtrail",
                "subagent": subagent.name,
                "summary": result.summary,
                "changes_detected_count": len(result.changes_detected),
                "trace_keys_found": result.trace_keys_found,
                "cost_usd": result.cost_usd,
                "session_spent_usd": ctx.spent_usd,
                "session_budget_usd": ctx.budget_usd,
            }
        )

    return result.model_dump_json()

__all__ = [
    "analyze_cloudtrail",
    "CloudTrailSubagent",
    "_get_subagent",
    "_reset_subagent_for_tests",
]
