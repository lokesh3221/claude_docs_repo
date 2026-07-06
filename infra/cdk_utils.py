"""Portable CDK helpers (any account/region; no hard-coded ARNs)."""

from __future__ import annotations

import hashlib
import json
import subprocess
from pathlib import Path

import aws_cdk as cdk
import constructs

_PROJECT_ROOT = Path(__file__).resolve().parents[1]
_ENV_FILE = _PROJECT_ROOT / ".env"


def _require_context(node: constructs.Node, key: str) -> str:
    """Return a CDK context value, or empty string with a warning if missing.

    Uses Annotations.of().add_warning() so that ``cdk synth`` completes for
    *all* stacks — enabling per-stack deployment — while still surfacing a
    clear message about what's missing.  The actual deploy of the affected
    stack will fail with a descriptive CloudFormation error (e.g. empty
    password, empty API URL) rather than silently succeeding.
    """
    value = node.try_get_context(key)
    if value:
        return str(value)
    scope = node.scope if node.scope else node
    cdk.Annotations.of(scope).add_warning(
        f"CDK context key '{key}' not provided. "
        f"Pass via: cdk deploy -c {key}=<value>"
    )
    return ""


def stable_ticket_api_key(stack: cdk.Stack) -> str:
    """Deterministic API key value shared by API Gateway and AgentCore for this stack env."""
    raw = f"{stack.stack_name}-{stack.account}-{stack.region}"
    return hashlib.sha256(raw.encode()).hexdigest()[:32]


def validate_bedrock_models(region: str, config) -> None:
    """Verify that all Bedrock models referenced in constants.py are available.

    Checks both foundation models and cross-region inference profiles.
    Raises SystemExit with a clear message if any model is missing.
    """
    models_to_check = {
        "BEDROCK_EMBED_MODEL_ID": config.BEDROCK_EMBED_MODEL_ID,
        "BEDROCK_CONVERSE_MODEL_ID": config.BEDROCK_CONVERSE_MODEL_ID,
        "BEDROCK_CLAUDE_SONNET_MODEL_ID": config.BEDROCK_CLAUDE_SONNET_MODEL_ID,
        "BEDROCK_NOVA_PRO_MODEL_ID": config.BEDROCK_NOVA_PRO_MODEL_ID,
    }

    # Fetch available foundation models
    available: set[str] = set()
    try:
        result = subprocess.run(
            ["aws", "bedrock", "list-foundation-models", "--region", region,
             "--query", "modelSummaries[].modelId", "--output", "json"],
            capture_output=True, text=True, timeout=30,
        )
        if result.returncode == 0:
            available.update(json.loads(result.stdout))
    except (subprocess.TimeoutExpired, FileNotFoundError, json.JSONDecodeError):
        pass

    # Fetch cross-region inference profiles (for apac.*/global.* model IDs)
    try:
        result = subprocess.run(
            ["aws", "bedrock", "list-inference-profiles", "--region", region,
             "--query", "inferenceProfileSummaries[].inferenceProfileId", "--output", "json"],
            capture_output=True, text=True, timeout=30,
        )
        if result.returncode == 0:
            available.update(json.loads(result.stdout))
    except (subprocess.TimeoutExpired, FileNotFoundError, json.JSONDecodeError):
        pass

    if not available:
        print("WARNING: Could not verify Bedrock model availability (AWS CLI call failed). Continuing.")
        return

    missing = {name: model_id for name, model_id in models_to_check.items() if model_id not in available}

    if missing:
        lines = [f"ERROR: The following Bedrock models are not available in {region}:\n"]
        for name, model_id in missing.items():
            lines.append(f"  {name} = {model_id}")
        lines.append("\nEnable them in the Bedrock console or update constants.py with available model IDs.")
        raise SystemExit("\n".join(lines))


def update_env_file(entries: dict[str, str]) -> None:
    """Add or update key=value pairs in the repo-root .env file.

    Existing keys are updated in-place; new keys are appended.
    Other entries in the file are left untouched so multiple
    constructs (DynamoDB, RDS, Lambda, etc.) can share one .env.
    """
    lines: list[str] = []
    if _ENV_FILE.exists():
        lines = _ENV_FILE.read_text().splitlines()

    existing_keys: dict[str, int] = {}
    for idx, line in enumerate(lines):
        stripped = line.strip()
        if stripped and not stripped.startswith("#") and "=" in stripped:
            key = stripped.split("=", 1)[0]
            existing_keys[key] = idx

    for key, value in entries.items():
        if key in existing_keys:
            lines[existing_keys[key]] = f"{key}={value}"
        else:
            lines.append(f"{key}={value}")

    _ENV_FILE.write_text("\n".join(lines) + "\n")
