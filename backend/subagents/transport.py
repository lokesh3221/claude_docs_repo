from __future__ import annotations

import json
import os
from typing import Callable, Optional, Protocol

import boto3
from botocore.config import Config

def _default_agentcore_config() -> Config:
    return Config(
        connect_timeout=int(os.environ.get("RCA_SUBAGENT_CONNECT_TIMEOUT_SECONDS", "5")),
        read_timeout=int(os.environ.get("RCA_SUBAGENT_READ_TIMEOUT_SECONDS", "300")),
        retries={
            "max_attempts": int(os.environ.get("RCA_SUBAGENT_MAX_ATTEMPTS", "3")),
            "mode": "standard",
        },
    )

class SubagentTransport(Protocol):
    def invoke(self, payload: dict) -> dict: ...

class LocalTransport:
    def __init__(self, fn: Callable[[dict], dict]) -> None:
        self._fn = fn

    def invoke(self, payload: dict) -> dict:
        return self._fn(payload)

class AgentCoreTransport:
    def __init__(
        self,
        runtime_arn: str,
        region: Optional[str] = None,
        qualifier: Optional[str] = None,
        config: Optional[Config] = None,
    ) -> None:
        self.runtime_arn = runtime_arn
        self.qualifier = qualifier
        region = region or os.environ.get("AWS_REGION") or "ap-south-1"
        self._client = boto3.client(
            "bedrock-agentcore",
            region_name=region,
            config=config or _default_agentcore_config(),
        )

    def invoke(self, payload: dict) -> dict:
        kwargs = {
            "agentRuntimeArn": self.runtime_arn,
            "payload": json.dumps(payload).encode(),
            "contentType": "application/json",
            "accept": "application/json",
        }
        if self.qualifier:
            kwargs["qualifier"] = self.qualifier

        response = self._client.invoke_agent_runtime(**kwargs)
        body = response["response"].read()
        if isinstance(body, (bytes, bytearray)):
            body = body.decode()
        return json.loads(body)

def pick_transport(
    runtime_arn_env_var: str,
    local_fn: Callable[[dict], dict],
) -> SubagentTransport:
    arn = os.environ.get(runtime_arn_env_var, "").strip()
    if arn:
        return AgentCoreTransport(runtime_arn=arn)
    return LocalTransport(fn=local_fn)
