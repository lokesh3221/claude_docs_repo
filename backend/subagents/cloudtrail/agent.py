from __future__ import annotations

import json
import logging
import os
import re
from pathlib import Path

from strands import Agent

from ..base import CloudTrailResult, make_bedrock_model, make_conversation_manager
from ..parsing import parse_final_json
from .tools import get_trail_status, lookup_events, query_cloudtrail_logs

logger = logging.getLogger(__name__)

_PROMPT_PATH = Path(__file__).resolve().parent / "prompt.txt"
_DEFAULT_MODEL = "apac.anthropic.claude-sonnet-4-20250514-v1:0"

_BYTES_SCANNED_PATTERN = re.compile(r'"bytesScanned"\s*:\s*([\d.]+)')
_INSIGHTS_USD_PER_GB = 0.005

def _load_prompt() -> str:
    return _PROMPT_PATH.read_text(encoding="utf-8").strip()

def _estimate_cost_usd(raw_text: str) -> float:
    matches = _BYTES_SCANNED_PATTERN.findall(raw_text)
    if not matches:
        return 0.0
    total_bytes = sum(float(b) for b in matches)
    return round((total_bytes / (1024 ** 3)) * _INSIGHTS_USD_PER_GB, 6)

def _parse_final_json(text: str) -> dict:
    return parse_final_json(
        text,
        fallback_extras={
            "findings": [],
            "changes_detected": [],
            "cross_service_calls": [],
            "trace_keys_found": [],
        },
    )

class CloudTrailSubagent:
    name = "cloudtrail"

    def __init__(self) -> None:
        self._system_prompt = _load_prompt()
        self._model_id = os.environ.get("CLOUDTRAIL_SUBAGENT_MODEL") or os.environ.get(
            "MODEL_ID", _DEFAULT_MODEL
        )

    def _build_agent(self) -> Agent:
        return Agent(
            tools=[get_trail_status, lookup_events, query_cloudtrail_logs],
            model=make_bedrock_model(self._model_id, temperature=0.1),
            system_prompt=self._system_prompt,
            conversation_manager=make_conversation_manager(),
        )

    def run(self, task: dict) -> CloudTrailResult:
        service_names = task.get("service_names") or []
        time_frame = task.get("time_frame", "6h")
        incident_description = task.get("incident_description", "")
        role_arns = task.get("role_arns") or []
        trace_key_hints = task.get("trace_key_hints") or []

        print(
            f"[CT] run | services={len(service_names)} time_frame={time_frame} "
            f"role_arns={len(role_arns)} trace_hints={len(trace_key_hints)}",
            flush=True,
        )

        sections = [
            f"service_names: {json.dumps(service_names)}",
            f"time_frame: {time_frame}",
            f"incident_description: {incident_description}",
        ]
        if role_arns:
            sections.append(f"role_arns: {json.dumps(role_arns)}")
        if trace_key_hints:
            sections.append(f"trace_key_hints: {json.dumps(trace_key_hints)}")
        sections.append(
            "\nVerify trail health, run lookup_events per suspect, then trace if "
            "needed. Respond with the final JSON object."
        )
        user_msg = "\n".join(sections)

        agent = self._build_agent()
        try:
            agent_result = agent(user_msg)
        except Exception as exc:
            logger.exception("CloudTrailSubagent run failed")
            print(f"[CT] FAILED: {type(exc).__name__}: {exc}", flush=True)
            return CloudTrailResult(
                summary=f"CloudTrail sub-agent failed: {exc}",
                raw={"error": str(exc), "type": type(exc).__name__},
            )

        raw_text = str(agent_result)
        parsed = _parse_final_json(raw_text)
        cost_usd = _estimate_cost_usd(raw_text)

        result = CloudTrailResult(
            summary=str(parsed.get("summary") or "").strip() or raw_text[:500],
            findings=list(parsed.get("findings") or []),
            changes_detected=list(parsed.get("changes_detected") or []),
            cross_service_calls=list(parsed.get("cross_service_calls") or []),
            trace_keys_found=list(parsed.get("trace_keys_found") or []),
            cost_usd=cost_usd,
            raw={"parsed": parsed, "agent_text": raw_text},
        )

        print(
            f"[CT] result | changes={len(result.changes_detected)} "
            f"cross_calls={len(result.cross_service_calls)} "
            f"trace_keys={len(result.trace_keys_found)} "
            f"cost_usd=${result.cost_usd:.6f}",
            flush=True,
        )
        return result
