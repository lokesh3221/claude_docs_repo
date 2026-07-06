from __future__ import annotations

import json
import os
from typing import Any, Dict, List

import boto3

REQUIRED_AGENT_KEYS: List[str] = [
    "MODEL_ID",
    "AWS_REGION",
    "KNOWLEDGE_BASE_ID",
    "KB_NUM_RESULTS",
    "TICKET_CLASSIFICATION_API_URL",
    "TICKET_CLASSIFICATION_API_KEY",
    "SESSIONS_TABLE_NAME",
    "SESSION_TIMEOUT_SECONDS",
    "COGNITO_USER_POOL_ID",
    "COGNITO_CLIENT_ID",
    "PORT",
    "CUSTOMER_ID",
]

OPTIONAL_AGENT_KEYS: List[str] = [
    "CUSTOMER_DETAILS_API_URL",
    "CUSTOMER_DETAILS_API_KEY",
    "SPRINKLR_TOKEN_URL",
    "SPRINKLR_CASE_URL",
    "SPRINKLR_CLIENT_ID",
    "SPRINKLR_CLIENT_SECRET",
    "CRM_TYPE",
    "PROFILE_TYPE",
    "FEATURE_FLAGS",
    "ORDER_PROVIDER",
    "GUARDRAILS_JSON",
    "CRM_FIELD_MAP",
    "BRAND_NAME",
]

_loaded = False


def _infer_secrets_manager_region(secret_id: str) -> str:
    r = os.environ.get("AWS_REGION") or os.environ.get("AWS_DEFAULT_REGION")
    if r:
        return r
    if secret_id.startswith("arn:aws:secretsmanager:"):
        parts = secret_id.split(":")
        if len(parts) > 3 and parts[3]:
            return parts[3]
    raise RuntimeError(
        "Set AWS_REGION (or AWS_DEFAULT_REGION), or use a full Secrets Manager ARN for "
        "RUNTIME_CONFIG_SECRET_ID so the region can be inferred."
    )


def _stringify(value: Any) -> str:
    if isinstance(value, (dict, list)):
        return json.dumps(value)
    return str(value)


def load_runtime_config() -> None:
    global _loaded
    if _loaded:
        return

    secret_id = os.environ.get("RUNTIME_CONFIG_SECRET_ID")
    if not secret_id or not str(secret_id).strip():
        raise RuntimeError(
            "RUNTIME_CONFIG_SECRET_ID must be set to the Secrets Manager secret "
            "name or ARN that holds the full runtime JSON (UI + AgentCore)."
        )
    secret_id = str(secret_id).strip()

    region = _infer_secrets_manager_region(secret_id)
    client = boto3.client("secretsmanager", region_name=region)
    resp = client.get_secret_value(SecretId=secret_id)
    raw = resp.get("SecretString")
    if not raw:
        raise RuntimeError("Secrets Manager response has no SecretString")

    config: Dict[str, Any] = json.loads(raw)

    missing = [k for k in REQUIRED_AGENT_KEYS if k not in config or config[k] in (None, "")]
    if missing:
        raise RuntimeError(f"Secret JSON missing or empty required keys: {', '.join(missing)}")

    empty_optional = [k for k in OPTIONAL_AGENT_KEYS if k not in config or config[k] in (None, "")]
    if empty_optional:
        print(
            f"[RuntimeConfig] WARNING: optional keys empty (features will fail at call time): "
            f"{', '.join(empty_optional)}",
            flush=True,
        )

    for key, value in config.items():
        if value is None:
            continue
        os.environ[str(key)] = _stringify(value)

    _loaded = True
