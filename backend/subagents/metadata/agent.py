from __future__ import annotations

import json
import logging
import os
from pathlib import Path

from strands import Agent

from ..base import MetadataResult, make_bedrock_model, make_conversation_manager
from ..parsing import parse_final_json
from .tools import get_recent_changes, get_resource_config

logger = logging.getLogger(__name__)

_PROMPT_PATH = Path(__file__).resolve().parent / "prompt.txt"
_DEFAULT_MODEL = "apac.anthropic.claude-sonnet-4-20250514-v1:0"

def _load_prompt() -> str:
    return _PROMPT_PATH.read_text(encoding="utf-8").strip()

def _parse_final_json(text: str) -> dict:
    return parse_final_json(
        text,
        fallback_extras={
            "findings": [],
            "is_conclusive": False,
            "recommended_log_groups": [],
            "config_context": "",
            "resources_checked": [],
        },
    )

class MetadataSubagent:
    name = "metadata"

    def __init__(self) -> None:
        self._system_prompt = _load_prompt()
        self._model_id = os.environ.get("METADATA_SUBAGENT_MODEL") or os.environ.get(
            "MODEL_ID", _DEFAULT_MODEL
        )

    def _build_agent(self) -> Agent:
        return Agent(
            tools=[get_resource_config, get_recent_changes],
            model=make_bedrock_model(self._model_id, temperature=0.1),
            system_prompt=self._system_prompt,
            conversation_manager=make_conversation_manager(),
        )

    def run(self, task: dict) -> MetadataResult:
        service_names = task.get("service_names") or []
        time_frame = task.get("time_frame", "unknown")
        incident_description = task.get("incident_description", "")

        print(
            f"[Metadata] run | services={len(service_names)} | time_frame={time_frame}",
            flush=True,
        )

        user_msg = (
            f"service_names: {json.dumps(service_names)}\n"
            f"time_frame: {time_frame}\n"
            f"incident_description: {incident_description}\n\n"
            "Investigate each service. Call get_resource_config and "
            "get_recent_changes for each. Then analyze and respond with "
            "the final JSON object."
        )

        agent = self._build_agent()
        try:
            agent_result = agent(user_msg)
        except Exception as exc:
            logger.exception("MetadataSubagent run failed")
            print(f"[Metadata] FAILED: {type(exc).__name__}: {exc}", flush=True)
            return MetadataResult(
                summary=f"Metadata sub-agent failed: {exc}",
                is_conclusive=False,
                resources_checked=service_names,
                raw={"error": str(exc), "type": type(exc).__name__},
            )

        raw_text = str(agent_result)
        parsed = _parse_final_json(raw_text)

        result = MetadataResult(
            summary=str(parsed.get("summary") or "").strip() or raw_text[:500],
            findings=list(parsed.get("findings") or []),
            is_conclusive=bool(parsed.get("is_conclusive", False)),
            recommended_log_groups=list(parsed.get("recommended_log_groups") or []),
            config_context=str(parsed.get("config_context") or ""),
            resources_checked=list(parsed.get("resources_checked") or service_names),
            cost_usd=0.0,
            raw={"parsed": parsed, "agent_text": raw_text},
        )

        print(
            f"[Metadata] result | findings={len(result.findings)} "
            f"| is_conclusive={result.is_conclusive}",
            flush=True,
        )
        return result
