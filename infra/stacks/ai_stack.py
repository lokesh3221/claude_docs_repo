from __future__ import annotations

import re

import aws_cdk as cdk
import constructs
from aws_cdk import Stack

import config
from infra.cdk_utils import _require_context
from infra.constructs.bedrock.knowledge_base import BedrockKnowledgeBaseConstruct
from infra.stacks.auth_stack import AuthStack
from infra.stacks.foundation_stack import FoundationStack


def _agentcore_safe_name(value: str, *, suffix: str = "", max_length: int = 48) -> str:
    """Normalize AgentCore names: leading letter, then letters/digits/underscores."""
    sanitized = re.sub(r"[^A-Za-z0-9_]", "_", value)
    if not sanitized or not sanitized[0].isalpha():
        sanitized = f"A{sanitized}"
    if suffix:
        suffix = re.sub(r"[^A-Za-z0-9_]", "_", suffix)
        trimmed = sanitized[: max_length - len(suffix)]
        return f"{trimmed}{suffix}"
    return sanitized[:max_length]


class AIStack(Stack):
    """Bedrock Knowledge Base — depends on FoundationStack and AuthStack."""

    def __init__(
        self,
        scope: constructs.Construct,
        construct_id: str,
        *,
        foundation: FoundationStack,
        auth: AuthStack,
        stage: str,
        env: cdk.Environment,
    ) -> None:
        super().__init__(
            scope,
            construct_id,
            termination_protection=(stage == "prod"),
            env=env,
        )

        self.add_dependency(auth)

        self._kb = BedrockKnowledgeBaseConstruct(
            self,
            "BedrockKnowledgeBase",
            network=foundation.network,
            rds=foundation.rds,
            storage=foundation.storage,
            config=config,
        )

    @property
    def knowledge_base_id(self) -> str:
        return self._kb.knowledge_base_id

    @property
    def data_source_id(self) -> str:
        return self._kb.data_source_id
