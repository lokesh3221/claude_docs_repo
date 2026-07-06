from __future__ import annotations

import json
import os
from typing import Optional

from strands import tool

from subagents import context as investigation
from subagents.transport import AgentCoreTransport

_transports: dict[str, AgentCoreTransport] = {}

def _transport(env_var: str) -> AgentCoreTransport:
    if env_var not in _transports:
        arn = os.environ.get(env_var, "")
        if not arn:
            raise RuntimeError(
                f"Subagent runtime ARN not configured. "
                f"Expected env var: {env_var!r}. "
                "Check RUNTIME_CONFIG_SECRET_ID is set and Secrets Manager "
                "is reachable from this runtime."
            )
        _transports[env_var] = AgentCoreTransport(runtime_arn=arn)
    return _transports[env_var]

def _invoke(env_var: str, payload: dict) -> str:
    try:
        result = _transport(env_var).invoke(payload)
        return json.dumps(result) if isinstance(result, dict) else str(result)
    except Exception as exc:
        return json.dumps({"error": "subagent_invocation_failed", "message": str(exc)})

@tool
def analyze_service_metadata(
    service_names: list[str],
    time_frame: str,
    incident_description: str,
) -> str:
    ctx = investigation.current()
    session_id = ctx.session_id if ctx is not None else "n/a"

    print(
        f"\n[Subagent→AgentCore] analyze_service_metadata | session={session_id} "
        f"| services={service_names} | time_frame={time_frame}",
        flush=True,
    )

    if ctx is not None:
        try:
            ctx.check_budget()
        except investigation.BudgetExceeded as exc:
            ctx.emit_event(
                {"type": "budget-exceeded", "tool": "analyze_service_metadata", "reason": str(exc)}
            )
            return json.dumps({"error": "budget_exceeded", "message": str(exc)})
        ctx.emit_event(
            {
                "type": "tool-start",
                "tool": "analyze_service_metadata",
                "subagent": "metadata-subagent",
                "input": {
                    "service_names": service_names,
                    "time_frame": time_frame,
                    "incident_description": incident_description,
                },
            }
        )

    payload = {
        "service_names": service_names,
        "time_frame": time_frame,
        "incident_description": incident_description,
    }
    if ctx is not None:
        payload["session_id"] = session_id

    result_json = _invoke("METADATA_RUNTIME_ARN", payload)

    if ctx is not None:
        try:
            r = json.loads(result_json)
            ctx.emit_event(
                {
                    "type": "tool-result",
                    "tool": "analyze_service_metadata",
                    "subagent": "metadata-subagent",
                    "summary": r.get("summary", ""),
                    "is_conclusive": r.get("is_conclusive", False),
                    "cost_usd": r.get("cost_usd", 0.0),
                    "session_spent_usd": ctx.spent_usd,
                    "session_budget_usd": ctx.budget_usd,
                }
            )
        except Exception:
            pass

    return result_json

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
        f"\n[Subagent→AgentCore] analyze_cloudtrail | session={session_id} "
        f"services={service_names} time_frame={time_frame} "
        f"role_arns={'yes' if role_arns else 'no'} "
        f"trace_hints={len(trace_key_hints) if trace_key_hints else 0}",
        flush=True,
    )

    if ctx is not None:
        try:
            ctx.check_budget()
        except investigation.BudgetExceeded as exc:
            ctx.emit_event(
                {"type": "budget-exceeded", "tool": "analyze_cloudtrail", "reason": str(exc)}
            )
            return json.dumps({"error": "budget_exceeded", "message": str(exc)})
        ctx.emit_event(
            {
                "type": "tool-start",
                "tool": "analyze_cloudtrail",
                "subagent": "cloudtrail-subagent",
                "input": {
                    "service_names": service_names,
                    "time_frame": time_frame,
                    "has_role_arns": bool(role_arns),
                    "trace_hint_count": len(trace_key_hints) if trace_key_hints else 0,
                },
            }
        )

    payload = {
        "service_names": service_names,
        "time_frame": time_frame,
        "incident_description": incident_description,
        "role_arns": role_arns or [],
        "trace_key_hints": trace_key_hints or [],
    }
    if ctx is not None:
        payload["session_id"] = session_id

    result_json = _invoke("CLOUDTRAIL_RUNTIME_ARN", payload)

    if ctx is not None:
        try:
            r = json.loads(result_json)
            ctx.emit_event(
                {
                    "type": "tool-result",
                    "tool": "analyze_cloudtrail",
                    "subagent": "cloudtrail-subagent",
                    "summary": r.get("summary", ""),
                    "changes_detected_count": len(r.get("changes_detected", [])),
                    "trace_keys_found": r.get("trace_keys_found", []),
                    "cost_usd": r.get("cost_usd", 0.0),
                    "session_spent_usd": ctx.spent_usd,
                    "session_budget_usd": ctx.budget_usd,
                }
            )
        except Exception:
            pass

    return result_json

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
        f"\n[Subagent→AgentCore] analyze_cloudwatch | session={session_id} "
        f"log_group={log_group} time_frame={time_frame}",
        flush=True,
    )

    if ctx is not None:
        try:
            ctx.check_budget()
        except investigation.BudgetExceeded as exc:
            ctx.emit_event(
                {"type": "budget-exceeded", "tool": "analyze_cloudwatch", "reason": str(exc)}
            )
            return json.dumps({"error": "budget_exceeded", "message": str(exc)})
        ctx.emit_event(
            {
                "type": "tool-start",
                "tool": "analyze_cloudwatch",
                "subagent": "cloudwatch-subagent",
                "input": {
                    "log_group": log_group,
                    "time_frame": time_frame,
                    "status_code": status_code,
                },
            }
        )

    payload = {
        "log_group": log_group,
        "time_frame": time_frame,
        "status_code": status_code,
        "context": context,
        "metadata_findings": metadata_findings,
    }
    if ctx is not None:
        payload["session_id"] = session_id

    result_json = _invoke("CLOUDWATCH_RUNTIME_ARN", payload)

    if ctx is not None:
        try:
            r = json.loads(result_json)
            ctx.emit_event(
                {
                    "type": "tool-result",
                    "tool": "analyze_cloudwatch",
                    "subagent": "cloudwatch-subagent",
                    "summary": r.get("summary", ""),
                    "cost_usd": r.get("cost_usd", 0.0),
                    "session_spent_usd": ctx.spent_usd,
                    "session_budget_usd": ctx.budget_usd,
                }
            )
        except Exception:
            pass

    return result_json

@tool
def analyze_vpc_flow_logs(
    time_frame: str,
    suspect_services: Optional[list[str]] = None,
    context: Optional[str] = None,
) -> str:
    ctx = investigation.current()
    session_id = ctx.session_id if ctx is not None else "n/a"

    print(
        f"\n[Subagent→AgentCore] analyze_vpc_flow_logs | session={session_id} "
        f"time_frame={time_frame} suspects={suspect_services}",
        flush=True,
    )

    if ctx is not None:
        try:
            ctx.check_budget()
        except investigation.BudgetExceeded as exc:
            ctx.emit_event(
                {"type": "budget-exceeded", "tool": "analyze_vpc_flow_logs", "reason": str(exc)}
            )
            return json.dumps({"error": "budget_exceeded", "message": str(exc)})
        ctx.emit_event(
            {
                "type": "tool-start",
                "tool": "analyze_vpc_flow_logs",
                "subagent": "vpcflow-subagent",
                "input": {
                    "time_frame": time_frame,
                    "suspect_services": suspect_services,
                },
            }
        )

    payload = {
        "time_frame": time_frame,
        "suspect_services": suspect_services or [],
        "context": context,
    }
    if ctx is not None:
        payload["session_id"] = session_id

    result_json = _invoke("VPCFLOW_RUNTIME_ARN", payload)

    if ctx is not None:
        try:
            r = json.loads(result_json)
            ctx.emit_event(
                {
                    "type": "tool-result",
                    "tool": "analyze_vpc_flow_logs",
                    "subagent": "vpcflow-subagent",
                    "summary": r.get("summary", ""),
                    "cost_usd": r.get("cost_usd", 0.0),
                    "session_spent_usd": ctx.spent_usd,
                    "session_budget_usd": ctx.budget_usd,
                }
            )
        except Exception:
            pass

    return result_json

_HANDLERS = [
    analyze_service_metadata,
    analyze_cloudtrail,
    analyze_cloudwatch,
    analyze_vpc_flow_logs,
]

def subagent_handlers() -> list:
    return list(_HANDLERS)
