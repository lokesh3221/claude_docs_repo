from __future__ import annotations

import logging
import os
import re
from pathlib import Path

from strands import Agent

from ..aws_helpers import resolve_log_group_arn
from ..base import SubagentResult, make_bedrock_model, make_conversation_manager
from ..parsing import parse_final_json
from .tools import (
    describe_log_group,
    detect_log_type,
    estimate_query_cost,
    get_active_alarms,
    get_metric_data,
    get_volume_profile,
    list_recent_log_streams,
    run_logs_insights_query,
)

logger = logging.getLogger(__name__)

_PROMPT_PATH = Path(__file__).resolve().parent / "prompt.txt"
_DEFAULT_MODEL = "apac.anthropic.claude-sonnet-4-20250514-v1:0"

_TRACE_ID_PATTERN = re.compile(r"\b1-[0-9a-f]{8}-[0-9a-f]{24}\b")
_BYTES_SCANNED_PATTERN = re.compile(r'"bytesScanned"\s*:\s*([\d.]+)')
_INSIGHTS_USD_PER_GB = 0.005

def _estimate_cost_usd(raw_text: str) -> float:
    matches = _BYTES_SCANNED_PATTERN.findall(raw_text)
    if not matches:
        return 0.0
    total_bytes = sum(float(b) for b in matches)
    return round((total_bytes / (1024 ** 3)) * _INSIGHTS_USD_PER_GB, 6)

def _load_prompt() -> str:
    return _PROMPT_PATH.read_text(encoding="utf-8").strip()

def _parse_final_json(text: str) -> dict:
    return parse_final_json(
        text,
        fallback_extras={"findings": [], "evidence": [], "trace_ids": []},
    )

def _harvest_trace_ids(parsed: dict, raw_text: str) -> list[str]:
    found: list[str] = list(parsed.get("trace_ids") or [])
    seen = set(found)
    for ev in parsed.get("evidence") or []:
        tid = (ev or {}).get("trace_id") or ""
        if tid and tid not in seen:
            seen.add(tid)
            found.append(tid)
    for tid in _TRACE_ID_PATTERN.findall(raw_text):
        if tid not in seen:
            seen.add(tid)
            found.append(tid)
    return found

class CloudWatchSubagent:
    name = "cloudwatch"

    def __init__(self) -> None:
        self._system_prompt = _load_prompt()
        self._model_id = os.environ.get("CW_SUBAGENT_MODEL") or os.environ.get(
            "MODEL_ID", _DEFAULT_MODEL
        )

    def _build_agent(self) -> Agent:
        return Agent(
            tools=[
                describe_log_group,
                get_volume_profile,
                detect_log_type,
                estimate_query_cost,
                get_metric_data,
                get_active_alarms,
                list_recent_log_streams,
                run_logs_insights_query,
            ],
            model=make_bedrock_model(self._model_id, temperature=0.1),
            system_prompt=self._system_prompt,
            conversation_manager=make_conversation_manager(),
        )

    def run(self, task: dict) -> SubagentResult:
        log_group_arn = resolve_log_group_arn(task["log_group"])
        log_group_name = task["log_group"] if not task["log_group"].startswith("arn:") else log_group_arn.rsplit(":", 1)[-1]
        metadata = task.get("metadata_findings")

        print(
            f"[CW] run | log_group={log_group_name!r} "
            f"| time_frame={task['time_frame']} "
            f"| metadata={'yes' if metadata else 'no'}",
            flush=True,
        )

        sections = [
            f"log_group_name: {log_group_name}",
            f"log_group_arn: {log_group_arn}",
            f"time_frame: {task['time_frame']}",
            f"status_code: {task.get('status_code') or '(none)'}",
            f"context: {task.get('context') or '(none)'}",
        ]
        if metadata:
            sections.append(f"\nSERVICE METADATA (from metadata sub-agent):\n{metadata}")
        sections.append(
            "\nRun free recon first, then targeted Logs Insights queries if needed. "
            "Respond with the final JSON object."
        )
        user_msg = "\n".join(sections)

        agent = self._build_agent()
        try:
            agent_result = agent(user_msg)
        except Exception as exc:
            logger.exception("CloudWatchSubagent run failed")
            print(f"[CW] FAILED: {type(exc).__name__}: {exc}", flush=True)
            return SubagentResult(
                summary=f"CloudWatch sub-agent failed: {exc}",
                raw={"error": str(exc), "type": type(exc).__name__},
            )

        raw_text = str(agent_result)
        parsed = _parse_final_json(raw_text)
        trace_ids = _harvest_trace_ids(parsed, raw_text)
        cost_usd = _estimate_cost_usd(raw_text)

        print(
            f"[CW] result | findings={len(parsed.get('findings') or [])} "
            f"evidence={len(parsed.get('evidence') or [])} "
            f"trace_ids={len(trace_ids)} cost_usd=${cost_usd:.6f}",
            flush=True,
        )

        return SubagentResult(
            summary=str(parsed.get("summary") or "").strip() or raw_text[:500],
            findings=list(parsed.get("findings") or []),
            evidence=list(parsed.get("evidence") or []),
            trace_ids=trace_ids,
            cost_usd=cost_usd,
            raw={"parsed": parsed, "agent_text": raw_text},
        )
