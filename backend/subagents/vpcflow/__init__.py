from __future__ import annotations

import json
import logging
from typing import Optional

from strands import tool

from .. import context as investigation
from .agent import VPCFlowSubagent

logger = logging.getLogger(__name__)

_subagent: Optional[VPCFlowSubagent] = None

def _get_subagent() -> VPCFlowSubagent:
    global _subagent
    if _subagent is None:
        _subagent = VPCFlowSubagent()
    return _subagent

def _reset_subagent_for_tests() -> None:
    global _subagent
    _subagent = None

@tool
def analyze_vpc_flow_logs(
    time_frame: str,
    suspect_services: Optional[list[str]] = None,
    context: Optional[str] = None,
) -> str:
    ctx = investigation.current()
    session_id = ctx.session_id if ctx is not None else "n/a"

    print(
        f"\n[Subagent] analyze_vpc_flow_logs | session={session_id} "
        f"time_frame={time_frame} suspects={suspect_services} "
        f"context={context!r}",
        flush=True,
    )

    if ctx is not None:
        try:
            ctx.check_budget()
        except investigation.BudgetExceeded as exc:
            print(f"[Subagent] BUDGET EXCEEDED: {exc}", flush=True)
            ctx.emit_event(
                {"type": "budget-exceeded", "tool": "analyze_vpc_flow_logs", "reason": str(exc)}
            )
            return json.dumps({"error": "budget_exceeded", "message": str(exc)})

    subagent = _get_subagent()
    task: dict = {
        "time_frame": time_frame,
        "suspect_services": suspect_services or [],
        "context": context or "",
    }

    if ctx is not None:
        task["session_id"] = ctx.session_id
        ctx.emit_event(
            {
                "type": "tool-start",
                "tool": "analyze_vpc_flow_logs",
                "subagent": subagent.name,
                "input": {
                    "time_frame": time_frame,
                    "suspect_services": suspect_services or [],
                    "has_context": bool(context),
                },
            }
        )

    try:
        result = subagent.run(task)
    except Exception as exc:
        logger.exception("analyze_vpc_flow_logs failed")
        print(f"[Subagent] INVOCATION FAILED: {type(exc).__name__}: {exc}", flush=True)
        if ctx is not None:
            ctx.emit_event(
                {"type": "tool-error", "tool": "analyze_vpc_flow_logs", "error": str(exc)}
            )
        return json.dumps({"error": "subagent_invocation_failed", "message": str(exc)})

    print(
        f"[Subagent] complete | summary={result.summary[:120]!r} "
        f"rejects={len(result.rejected_flows)} "
        f"anomalies={len(result.traffic_anomalies)} "
        f"connectivity={len(result.connectivity_verified)} "
        f"cost_usd=${result.cost_usd:.4f}",
        flush=True,
    )

    if ctx is not None:
        ctx.record(subagent.name, result)
        ctx.emit_event(
            {
                "type": "tool-result",
                "tool": "analyze_vpc_flow_logs",
                "subagent": subagent.name,
                "summary": result.summary,
                "rejected_flow_count": len(result.rejected_flows),
                "connectivity_verified": result.connectivity_verified,
                "cost_usd": result.cost_usd,
                "session_spent_usd": ctx.spent_usd,
                "session_budget_usd": ctx.budget_usd,
            }
        )

    return result.model_dump_json()

__all__ = [
    "analyze_vpc_flow_logs",
    "VPCFlowSubagent",
    "_get_subagent",
    "_reset_subagent_for_tests",
]
