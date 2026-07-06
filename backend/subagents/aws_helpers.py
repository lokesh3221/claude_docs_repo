from __future__ import annotations

import os
from functools import lru_cache
from typing import Optional

import boto3

def _default_region() -> str:
    return os.environ.get("AWS_REGION") or os.environ.get("AWS_DEFAULT_REGION") or "ap-south-1"

@lru_cache(maxsize=1)
def get_account_id() -> str:

    override = os.environ.get("RCA_AWS_ACCOUNT_ID")
    if override:
        return override
    sts = boto3.client("sts", region_name=_default_region())
    return sts.get_caller_identity()["Account"]

def resolve_log_group_arn(
    log_group: str,
    region: Optional[str] = None,
    account_id: Optional[str] = None,
) -> str:

    s = log_group.strip()
    if s.startswith("arn:"):
        return s[:-2] if s.endswith(":*") else s

    region = region or _default_region()
    account_id = account_id or get_account_id()
    return f"arn:aws:logs:{region}:{account_id}:log-group:{s}"
