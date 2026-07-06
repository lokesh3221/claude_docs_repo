"""Load customer config files from local path or S3."""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any, Dict, Optional
from urllib.parse import urlparse

import boto3
import yaml

_CACHE: Dict[str, Any] = {}


def _project_root() -> Path:
    return Path(__file__).resolve().parents[2]


def _customer_config_dir() -> Path:
    customer_id = os.environ.get("CUSTOMER_ID", "")
    return _project_root() / "customers" / customer_id


def _read_s3(uri: str) -> str:
    parsed = urlparse(uri)
    if parsed.scheme != "s3":
        raise ValueError(f"Unsupported URI scheme: {uri}")
    bucket = parsed.netloc
    key = parsed.path.lstrip("/")
    client = boto3.client("s3", region_name=os.environ.get("AWS_REGION", "ap-south-1"))
    resp = client.get_object(Bucket=bucket, Key=key)
    return resp["Body"].read().decode("utf-8")


def _read_file_or_s3(local_name: str, env_key: str) -> Optional[str]:
    uri = os.environ.get(env_key, "").strip()
    if uri.startswith("s3://"):
        return _read_s3(uri)
    local_path = _customer_config_dir() / local_name
    if local_path.is_file():
        return local_path.read_text(encoding="utf-8")
    return None


def load_yaml_config(local_name: str, env_key: str = "") -> Dict[str, Any]:
    cache_key = f"yaml:{local_name}:{env_key}"
    if cache_key in _CACHE:
        return _CACHE[cache_key]
    raw = _read_file_or_s3(local_name, env_key)
    if not raw:
        _CACHE[cache_key] = {}
        return {}
    data = yaml.safe_load(raw) or {}
    _CACHE[cache_key] = data
    return data


def load_json_config(local_name: str, env_key: str = "") -> Dict[str, Any]:
    cache_key = f"json:{local_name}:{env_key}"
    if cache_key in _CACHE:
        return _CACHE[cache_key]
    raw = _read_file_or_s3(local_name, env_key)
    if not raw:
        env_json = os.environ.get(env_key, "").strip()
        if env_json.startswith("{"):
            data = json.loads(env_json)
            _CACHE[cache_key] = data
            return data
        _CACHE[cache_key] = {}
        return {}
    data = json.loads(raw)
    _CACHE[cache_key] = data
    return data


def load_text_config(local_name: str, env_key: str = "") -> str:
    cache_key = f"text:{local_name}:{env_key}"
    if cache_key in _CACHE:
        return _CACHE[cache_key]
    raw = _read_file_or_s3(local_name, env_key)
    if not raw:
        _CACHE[cache_key] = ""
        return ""
    _CACHE[cache_key] = raw
    return raw
