from __future__ import annotations

import json
import logging
from typing import Optional

from strands import tool

from .. import context as investigation
from .agent import CloudWatchSubagent

logger = logging.getLogger(__name__)

_subagent: Optional[CloudWatchSubagent] = None

def _get_subagent() -> CloudWatchSubagent:
    global _subagent
    if _subagent is None:
        _subagent = CloudWatchSubagent()
    return _subagent

def _reset_subagent_for_tests() -> None:
    global _subagent
    _subagent = None

@tool
def analyze_cloudwatch(
    log_group: str,
    time_frame: str,
    status_code: Optional[str] = None,
    context: Optional[str] = None,
    metadata_findings: Optional[str] = None,
) -> str:
    ctx = investigation.current()
    session_id = ctx.session_id if ctx is not None else "n/a"

    print(
        f"\n[Subagent] analyze_cloudwatch | session={session_id} "
        f"| log_group={log_group} | time_frame={time_frame} "
        f"| status_code={status_code} | context={context!r} "
        f"| metadata={'yes' if metadata_findings else 'no'}",
        flush=True,
    )

    if ctx is not None:
        try:
            ctx.check_budget()
        except investigation.BudgetExceeded as exc:
            print(f"[Subagent] BUDGET EXCEEDED: {exc}", flush=True)
            ctx.emit_event(
                {"type": "budget-exceeded", "tool": "analyze_cloudwatch", "reason": str(exc)}
            )
            return json.dumps({"error": "budget_exceeded", "message": str(exc)})

    subagent = _get_subagent()
    task: dict = {
        "log_group": log_group,
        "time_frame": time_frame,
        "status_code": status_code,
        "context": context,
        "metadata_findings": metadata_findings,
    }

    if ctx is not None:
        task["session_id"] = ctx.session_id
        ctx.emit_event(
            {
                "type": "tool-start",
                "tool": "analyze_cloudwatch",
                "subagent": subagent.name,
                "input": {
                    "log_group": log_group,
                    "time_frame": time_frame,
                    "status_code": status_code,
                    "context": context,
                    "has_metadata": metadata_findings is not None,
                },
            }
        )

    try:
        result = subagent.run(task)
    except Exception as exc:
        logger.exception("analyze_cloudwatch failed")
        print(f"[Subagent] INVOCATION FAILED: {type(exc).__name__}: {exc}", flush=True)
        if ctx is not None:
            ctx.emit_event({"type": "tool-error", "tool": "analyze_cloudwatch", "error": str(exc)})
        return json.dumps({"error": "subagent_invocation_failed", "message": str(exc)})

    print(
        f"[Subagent] complete | summary={result.summary[:120]!r} "
        f"| findings={len(result.findings)} evidence={len(result.evidence)} "
        f"trace_ids={len(result.trace_ids)} | cost_usd=${result.cost_usd:.4f}",
        flush=True,
    )

    if ctx is not None:
        ctx.record(subagent.name, result)
        ctx.emit_event(
            {
                "type": "tool-result",
                "tool": "analyze_cloudwatch",
                "subagent": subagent.name,
                "summary": result.summary,
                "trace_ids": result.trace_ids,
                "cost_usd": result.cost_usd,
                "session_spent_usd": ctx.spent_usd,
                "session_budget_usd": ctx.budget_usd,
            }
        )

    return result.model_dump_json()

__all__ = ["analyze_cloudwatch", "CloudWatchSubagent", "_get_subagent", "_reset_subagent_for_tests"]
