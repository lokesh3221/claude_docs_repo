from __future__ import annotations

import os
from typing import Protocol, runtime_checkable

from pydantic import BaseModel, Field
from strands.agent.conversation_manager import SummarizingConversationManager
from strands.models import BedrockModel

_SUMMARY_RATIO = float(os.environ.get("RCA_SUMMARY_RATIO", "0.3"))
_PRESERVE_RECENT_MESSAGES = int(os.environ.get("RCA_PRESERVE_RECENT_MESSAGES", "10"))

def make_conversation_manager() -> SummarizingConversationManager:
    return SummarizingConversationManager(
        summary_ratio=_SUMMARY_RATIO,
        preserve_recent_messages=_PRESERVE_RECENT_MESSAGES,
    )

def make_bedrock_model(model_id: str, *, temperature: float = 0.1) -> BedrockModel:
    guardrail_id = os.environ.get("GUARDRAIL_ID", "").strip()
    guardrail_version = os.environ.get("GUARDRAIL_VERSION", "DRAFT")
    kwargs: dict = {"model_id": model_id, "temperature": temperature}
    if guardrail_id:
        kwargs["guardrail_config"] = {
            "guardrailIdentifier": guardrail_id,
            "guardrailVersion": guardrail_version,
        }
    return BedrockModel(**kwargs)

class SubagentResult(BaseModel):
    summary: str = Field(description="Human-readable narrative")
    findings: list[dict] = Field(default_factory=list, description="Structured analysis findings")
    evidence: list[dict] = Field(
        default_factory=list,
        description="Sample log lines / direct evidence the supervisor can quote",
    )
    trace_ids: list[str] = Field(
        default_factory=list,
        description="Trace IDs (X-Ray, request IDs) found in the data — for downstream sub-agents",
    )
    cost_usd: float = Field(default=0.0, description="Dollars spent in this sub-agent run")
    raw: dict = Field(default_factory=dict, description="Sub-agent specific payload")

class MetadataResult(BaseModel):
    summary: str = Field(description="One-line assessment of metadata findings")
    findings: list[dict] = Field(
        default_factory=list,
        description="Structured findings: severity, title, detail, resource",
    )
    is_conclusive: bool = Field(
        default=False,
        description="True if metadata alone explains the incident — supervisor can skip CloudWatch",
    )
    recommended_log_groups: list[str] = Field(
        default_factory=list,
        description="Log groups the CloudWatch agent should investigate if not conclusive",
    )
    config_context: str = Field(
        default="",
        description="Config summary forwarded to the CloudWatch agent as context",
    )
    resources_checked: list[str] = Field(default_factory=list)
    cost_usd: float = Field(default=0.0)
    raw: dict = Field(default_factory=dict)

class CloudTrailResult(BaseModel):
    summary: str = Field(description="One-line answer: who/what/when")
    findings: list[dict] = Field(default_factory=list)
    changes_detected: list[dict] = Field(
        default_factory=list,
        description="Write events from LookupEvents — resource, event_name, time, user, source_ip",
    )
    cross_service_calls: list[dict] = Field(
        default_factory=list,
        description="Downstream API calls traced via Logs Insights — from_role, to_service, error_code, time",
    )
    trace_keys_found: list[dict] = Field(
        default_factory=list,
        description="Correlation keys discovered in event data — name, value, service",
    )
    cost_usd: float = Field(default=0.0)
    raw: dict = Field(default_factory=dict)

class VPCFlowResult(BaseModel):
    summary: str = Field(description="One-line network-layer answer")
    findings: list[dict] = Field(default_factory=list)
    rejected_flows: list[dict] = Field(
        default_factory=list,
        description="REJECT flow groups — srcaddr, dstaddr, srcport, dstport, protocol, count",
    )
    traffic_anomalies: list[dict] = Field(
        default_factory=list,
        description="Spike / drop windows — description, time_window, severity",
    )
    connectivity_verified: list[dict] = Field(
        default_factory=list,
        description="Service-to-service connectivity — status: reachable | blocked | no_traffic",
    )
    cost_usd: float = Field(default=0.0)
    raw: dict = Field(default_factory=dict)

@runtime_checkable
class RecordableResult(Protocol):
    summary: str
    findings: list[dict]
    cost_usd: float

@runtime_checkable
class Subagent(Protocol):
    name: str

    def run(self, task: dict) -> RecordableResult: ...
