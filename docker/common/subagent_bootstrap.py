
from __future__ import annotations

import json
import os
from functools import lru_cache
from pathlib import Path
from typing import Any

import boto3
import yaml

from http_hardening import (  # noqa: F401
    MAX_BODY_BYTES,
    BodyTooLargeError,
    BoundedThreadingHTTPServer,
    client_safe_error,
    read_request_body,
)

def _region() -> str:
    return os.environ.get("AWS_REGION", "ap-south-1")

def load_runtime_config_from_secrets() -> None:
    secret_id = os.environ.get("RUNTIME_CONFIG_SECRET_ID", "").strip()
    if not secret_id:
        return
    try:
        sm = boto3.client("secretsmanager", region_name=_region())
        raw = sm.get_secret_value(SecretId=secret_id)["SecretString"]
        cfg = json.loads(raw)
        for key, val in cfg.items():
            os.environ.setdefault(key, str(val))
    except Exception as exc:
        print(f"[bootstrap] Secrets load failed: {exc}", flush=True)

def _local_app_context_path() -> Path:
    return Path("/app/app_context.yaml")

@lru_cache(maxsize=1)
def _load_yaml_s3_or_disk() -> dict[str, Any]:
    bucket = os.environ.get("S3_BUCKET_NAME", "").strip()
    key = os.environ.get("S3_CONFIG_KEY", "config/app_context.yaml")
    if bucket:
        try:
            obj = boto3.client("s3", region_name=_region()).get_object(
                Bucket=bucket, Key=key
            )
            return yaml.safe_load(obj["Body"].read().decode("utf-8")) or {}
        except Exception as exc:
            print(f"[bootstrap] S3 config read failed: {exc}", flush=True)
    p = _local_app_context_path()
    if p.is_file():
        return yaml.safe_load(p.read_text(encoding="utf-8")) or {}
    return {}

def _patch_tools_module(module_name: str) -> None:
    import importlib

    mod = importlib.import_module(module_name)
    if not hasattr(mod, "_load_app_context"):
        return
    old = getattr(mod, "_load_app_context")
    if hasattr(old, "cache_clear"):
        old.cache_clear()

    mod._load_app_context = _load_yaml_s3_or_disk  # type: ignore[assignment]

_TOOLS_MODULE = {
    "metadata": "subagents.metadata.tools",
    "cloudtrail": "subagents.cloudtrail.tools",
    "vpcflow": "subagents.vpcflow.tools",
}

def bootstrap(subagent_name: str) -> None:
    load_runtime_config_from_secrets()
    mod = _TOOLS_MODULE.get(subagent_name)
    if mod:
        _patch_tools_module(mod)
