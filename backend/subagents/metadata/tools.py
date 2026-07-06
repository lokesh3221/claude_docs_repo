from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from functools import lru_cache
from pathlib import Path
from typing import Optional

import boto3
import yaml
from strands import tool

_REGION = os.environ.get("AWS_REGION", "ap-south-1")
_APP_CONTEXT_PATH = Path(__file__).resolve().parent.parent.parent / "app_context.yaml"

_TYPE_MAP: dict[str, str] = {
    "compute": "AWS::Lambda::Function",
    "database:dynamodb": "AWS::DynamoDB::Table",
    "database:rds": "AWS::RDS::DBCluster",
    "api:rest": "AWS::ApiGateway::RestApi",
    "api:websocket": "AWS::ApiGatewayV2::Api",
    "auth": "AWS::Cognito::UserPool",
    "cdn": "AWS::CloudFront::Distribution",
    "storage": "AWS::S3::Bucket",
    "config": "AWS::SecretsManager::Secret",
}

@lru_cache(maxsize=1)
def _load_app_context() -> dict:
    if not _APP_CONTEXT_PATH.exists():
        return {}
    return yaml.safe_load(_APP_CONTEXT_PATH.read_text(encoding="utf-8")) or {}

def _resolve_type_name(svc: dict) -> Optional[str]:
    svc_type = (svc.get("type") or "").lower()
    desc = (svc.get("description") or "").lower()
    name = (svc.get("resource_name") or "").lower()

    if svc_type == "compute":
        return _TYPE_MAP["compute"]
    if svc_type == "database":
        if "dynamo" in name or "dynamo" in desc:
            return _TYPE_MAP["database:dynamodb"]
        return _TYPE_MAP["database:rds"]
    if svc_type == "api":
        if "websocket" in desc:
            return _TYPE_MAP["api:websocket"]
        return _TYPE_MAP["api:rest"]
    return _TYPE_MAP.get(svc_type)

def _cloudcontrol_client():
    return boto3.client("cloudcontrol", region_name=_REGION)

def _app_context_fallback(service_name: str, svc: dict) -> dict:
    return {
        "source": "app_context.yaml",
        "service_name": service_name,
        "type": svc.get("type"),
        "resource_name": svc.get("resource_name"),
        "resource_arn": svc.get("resource_arn"),
        "description": svc.get("description"),
        "dependencies": svc.get("dependencies", []),
        "failure_modes": svc.get("failure_modes", []),
        "log_group": svc.get("log_group"),
    }

def _fetch_resource_config(service_name: str) -> dict:
    services = _load_app_context().get("services", {})
    svc = services.get(service_name)
    if svc is None:
        return {"error": f"Service '{service_name}' not found in app_context.yaml"}

    identifier = svc.get("cloud_control_identifier") or svc.get("resource_name")
    type_name = _resolve_type_name(svc)

    if type_name is None or not identifier:
        print(
            f"[Metadata]   Cloud Control unsupported for type={svc.get('type')}; "
            f"using app_context fallback for {service_name}",
            flush=True,
        )
        return _app_context_fallback(service_name, svc)

    print(
        f"[Metadata]   GetResource | TypeName={type_name} Identifier={identifier}",
        flush=True,
    )
    try:
        client = _cloudcontrol_client()
        response = client.get_resource(TypeName=type_name, Identifier=identifier)
        properties = json.loads(response["ResourceDescription"]["Properties"])
        print(
            f"[Metadata]   ok | keys={list(properties.keys())[:8]}",
            flush=True,
        )
        return {
            "source": "cloud_control_api",
            "service_name": service_name,
            "type_name": type_name,
            "identifier": identifier,
            "properties": properties,
        }
    except Exception as exc:
        print(
            f"[Metadata]   Cloud Control failed: {type(exc).__name__}: {exc}; "
            f"falling back to app_context",
            flush=True,
        )
        fallback = _app_context_fallback(service_name, svc)
        fallback["cloud_control_error"] = f"{type(exc).__name__}: {exc}"
        fallback["lookup_status"] = "LOOKUP_FAILED"
        fallback["note"] = (
            "IMPORTANT: Cloud Control API lookup failed. This does NOT mean the "
            "resource was deleted. The identifier format may be incorrect, or the "
            "API may not support this resource type. Do NOT report this resource "
            "as missing or deleted. Use the app_context data as reference only."
        )
        return fallback

def _extract_last_modified(type_name: str, properties: dict) -> tuple[Optional[str], list[str]]:
    notes: list[str] = []
    last_modified: Optional[str] = None

    if "Lambda" in type_name:
        last_modified = properties.get("LastModified")
        if last_modified:
            notes.append(f"Lambda function code/config last updated: {last_modified}")

    elif "DBCluster" in type_name:
        notes.append(f"Cluster status: {properties.get('Status', 'unknown')}")
        pending = properties.get("PendingModifiedValues")
        if pending:
            notes.append(f"Pending modifications: {json.dumps(pending)}")

    elif "DynamoDB" in type_name:
        notes.append(f"Table status: {properties.get('TableStatus', 'unknown')}")

    elif "Secret" in type_name:
        last_changed = properties.get("LastChangedDate")
        last_rotated = properties.get("LastRotatedDate")
        if last_changed:
            last_modified = last_changed
            notes.append(f"Secret last changed: {last_changed}")
        if last_rotated:
            notes.append(f"Secret last rotated: {last_rotated}")

    elif "UserPool" in type_name:
        lm = properties.get("LastModifiedDate")
        if lm:
            last_modified = lm
            notes.append(f"User pool last modified: {lm}")

    elif "Distribution" in type_name:
        lm = properties.get("LastModifiedTime")
        if lm:
            last_modified = lm
            notes.append(f"Distribution last modified: {lm}")

    return last_modified, notes

def _lambda_last_modified_direct(service_name: str, config: dict) -> Optional[str]:
    services = _load_app_context().get("services", {})
    fn_name = (
        config.get("identifier")
        or services.get(service_name, {}).get("resource_name")
    )
    if not fn_name:
        return None
    try:
        client = boto3.client("lambda", region_name=_REGION)
        fn_config = client.get_function_configuration(FunctionName=fn_name)
        return fn_config.get("LastModified")
    except Exception as exc:
        print(f"[Metadata]   Lambda API fallback failed: {exc}", flush=True)
        return None

def _hours_since(ts: str) -> Optional[float]:
    try:
        if isinstance(ts, str):
            normalized = ts.replace("Z", "+00:00")
            dt = datetime.fromisoformat(normalized)
        else:
            dt = ts
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return round((datetime.now(timezone.utc) - dt).total_seconds() / 3600, 2)
    except Exception as exc:
        print(f"[Metadata]   timestamp parse failed: {exc}", flush=True)
        return None

@tool
def get_resource_config(service_name: str) -> str:
    print(f"\n[Metadata] get_resource_config | service={service_name}", flush=True)
    return json.dumps(_fetch_resource_config(service_name), default=str)

@tool
def get_recent_changes(service_name: str) -> str:
    print(f"\n[Metadata] get_recent_changes | service={service_name}", flush=True)
    config = _fetch_resource_config(service_name)

    if "error" in config:
        return json.dumps(config)

    source = config.get("source", "unknown")
    properties = config.get("properties") or {}
    type_name = config.get("type_name", "")
    print(
        f"[Metadata]   config source={source} "
        f"property_keys={list(properties.keys())[:10] if properties else '(none)'}",
        flush=True,
    )

    last_modified, notes = _extract_last_modified(type_name, properties)

    if last_modified is None and "Lambda" in type_name:
        last_modified = _lambda_last_modified_direct(service_name, config)
        if last_modified:
            notes.append(f"Lambda LastModified (direct API): {last_modified}")

    hours_since = _hours_since(last_modified) if last_modified else None

    if hours_since is None:
        signal = "No recent changes detected."
    elif hours_since < 1:
        signal = (
            f"Resource was modified {hours_since:.1f} hours ago — very recent and "
            "likely correlates with the incident."
        )
    elif hours_since < 24:
        signal = (
            f"Resource was modified {hours_since:.1f} hours ago — within the last "
            "day, may correlate."
        )
    else:
        signal = f"Resource last modified {hours_since:.1f} hours ago — not a recent change."

    result = {
        "service_name": service_name,
        "last_modified": str(last_modified) if last_modified else None,
        "hours_since_change": hours_since,
        "change_correlates_with_incident": (
            hours_since is not None and hours_since < 24
        ),
        "change_details": notes,
        "change_signal": signal,
    }
    print(
        f"[Metadata]   last_modified={last_modified} hours_since={hours_since}",
        flush=True,
    )
    return json.dumps(result, default=str)
