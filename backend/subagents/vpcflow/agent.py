from __future__ import annotations

import json
import logging
import os
import re
from pathlib import Path

from strands import Agent

from ..base import VPCFlowResult, make_bedrock_model, make_conversation_manager
from ..parsing import parse_final_json
from .tools import (
    describe_flow_log_group,
    get_flow_volume_profile,
    get_service_network_context,
    query_flow_logs,
)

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
            "rejected_flows": [],
            "traffic_anomalies": [],
            "connectivity_verified": [],
        },
    )

class VPCFlowSubagent:
    name = "vpcflow"

    def __init__(self) -> None:
        self._system_prompt = _load_prompt()
        self._model_id = os.environ.get("VPCFLOW_SUBAGENT_MODEL") or os.environ.get(
            "MODEL_ID", _DEFAULT_MODEL
        )

    def _build_agent(self) -> Agent:
        return Agent(
            tools=[
                describe_flow_log_group,
                get_flow_volume_profile,
                get_service_network_context,
                query_flow_logs,
            ],
            model=make_bedrock_model(self._model_id, temperature=0.1),
            system_prompt=self._system_prompt,
            conversation_manager=make_conversation_manager(),
        )

    def run(self, task: dict) -> VPCFlowResult:
        time_frame = task.get("time_frame", "15m")
        suspect_services = task.get("suspect_services") or []
        context = task.get("context") or ""

        print(
            f"[VPC] run | time_frame={time_frame} suspects={len(suspect_services)}",
            flush=True,
        )

        sections = [
            f"time_frame: {time_frame}",
            f"suspect_services: {json.dumps(suspect_services)}",
            f"context: {context or '(none)'}",
            "\nRun preflight + volume profile, then targeted REJECT / connectivity "
            "queries. Respond with the final JSON object.",
        ]
        user_msg = "\n".join(sections)

        agent = self._build_agent()
        try:
            agent_result = agent(user_msg)
        except Exception as exc:
            logger.exception("VPCFlowSubagent run failed")
            print(f"[VPC] FAILED: {type(exc).__name__}: {exc}", flush=True)
            return VPCFlowResult(
                summary=f"VPC Flow sub-agent failed: {exc}",
                raw={"error": str(exc), "type": type(exc).__name__},
            )

        raw_text = str(agent_result)
        parsed = _parse_final_json(raw_text)
        cost_usd = _estimate_cost_usd(raw_text)

        result = VPCFlowResult(
            summary=str(parsed.get("summary") or "").strip() or raw_text[:500],
            findings=list(parsed.get("findings") or []),
            rejected_flows=list(parsed.get("rejected_flows") or []),
            traffic_anomalies=list(parsed.get("traffic_anomalies") or []),
            connectivity_verified=list(parsed.get("connectivity_verified") or []),
            cost_usd=cost_usd,
            raw={"parsed": parsed, "agent_text": raw_text},
        )

        print(
            f"[VPC] result | rejects={len(result.rejected_flows)} "
            f"anomalies={len(result.traffic_anomalies)} "
            f"connectivity={len(result.connectivity_verified)} "
            f"cost_usd=${result.cost_usd:.6f}",
            flush=True,
        )
        return result
