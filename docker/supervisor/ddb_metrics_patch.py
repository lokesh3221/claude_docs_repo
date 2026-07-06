from __future__ import annotations

import copy
import json
import os
import time
from datetime import datetime, timezone
from typing import Any, Optional

import boto3
from botocore.exceptions import ClientError

_TABLE = os.environ.get("CHAT_HISTORY_TABLE_NAME", "")
_TTL = int(os.environ.get("CHAT_HISTORY_TTL_SECONDS", str(7 * 24 * 3600)))
_REGION = os.environ.get("AWS_REGION", "ap-south-1")
_MAX_RETRIES = 3

_tbl = None

def _table():
    global _tbl
    if _tbl is None and _TABLE:
        _tbl = boto3.resource("dynamodb", region_name=_REGION).Table(_TABLE)
    return _tbl

def _get_item(session_id: str) -> dict[str, Any]:
    t = _table()
    if not t:
        return {}
    try:
        resp = t.get_item(Key={"session_id": session_id})
        return resp.get("Item") or {}
    except ClientError as exc:
        print(f"[DDB-metrics] get_item failed: {exc}", flush=True)
        return {}

def _parse_metrics(raw_m: Any, session_id: str, empty_fn) -> dict:
    if isinstance(raw_m, str):
        try:
            return json.loads(raw_m)
        except json.JSONDecodeError:
            return empty_fn(session_id)
    if isinstance(raw_m, dict):
        return raw_m
    return empty_fn(session_id)

def _merge_turn(s: dict, session_id: str, turn: dict) -> dict:
    if not s.get("session_id"):
        s["session_id"] = session_id
    s["turn_count"] = int(s.get("turn_count", 0)) + 1
    s["input_tokens"] = int(s.get("input_tokens", 0)) + int(turn.get("input_tokens", 0))
    s["output_tokens"] = int(s.get("output_tokens", 0)) + int(turn.get("output_tokens", 0))
    s["total_tokens"] = int(s.get("total_tokens", 0)) + int(turn.get("total_tokens", 0))
    s["latency_seconds"] = round(
        float(s.get("latency_seconds", 0.0)) + float(turn.get("latency_seconds", 0.0)),
        2,
    )
    s["llm_cost_usd"] = round(
        float(s.get("llm_cost_usd", 0.0)) + float(turn.get("llm_cost_usd", 0.0)),
        6,
    )
    s["aws_api_cost_usd"] = round(
        float(s.get("aws_api_cost_usd", 0.0)) + float(turn.get("aws_api_cost_usd", 0.0)),
        6,
    )
    s["total_cost_usd"] = round(float(s["llm_cost_usd"]) + float(s["aws_api_cost_usd"]), 6)
    tools_called = list(s.get("tools_called") or [])
    for tname in turn.get("tools_called", []):
        if tname not in tools_called:
            tools_called.append(tname)
    s["tools_called"] = tools_called
    turns = list(s.get("turns") or [])
    turns.append(turn)
    s["turns"] = turns
    return s

def _write_metrics(session_id: str, metrics_obj: dict, expected_version: int) -> bool:
    t = _table()
    if not t:
        return True
    now = datetime.now(timezone.utc).isoformat()
    exp = int(time.time()) + _TTL
    new_version = expected_version + 1
    try:
        t.update_item(
            Key={"session_id": session_id},
            UpdateExpression="SET metrics = :m, last_updated = :lu, #ttl = :ttl, version = :nv",
            ConditionExpression="attribute_not_exists(version) OR version = :ev",
            ExpressionAttributeNames={"#ttl": "ttl"},
            ExpressionAttributeValues={
                ":m": json.dumps(metrics_obj),
                ":lu": now,
                ":ttl": exp,
                ":nv": new_version,
                ":ev": expected_version,
            },
        )
        return True
    except ClientError as exc:
        if exc.response.get("Error", {}).get("Code") == "ConditionalCheckFailedException":
            return False
        print(f"[DDB-metrics] update_item failed: {exc}", flush=True)
        return True

def patch_session_metrics() -> None:
    if not _TABLE:
        return

    import supervisor.agent as agent

    def _update_session_metrics(session_id: str, turn: dict) -> dict:
        with agent._metrics_lock:
            for _ in range(_MAX_RETRIES):
                row = _get_item(session_id)
                version = int(row.get("version", 0) or 0)
                s = _parse_metrics(row.get("metrics"), session_id, agent._empty_session_record)
                s = _merge_turn(s, session_id, turn)
                if _write_metrics(session_id, s, version):
                    agent._session_metrics[session_id] = copy.deepcopy(s)
                    return copy.deepcopy(s)
            row = _get_item(session_id)
            s = _parse_metrics(row.get("metrics"), session_id, agent._empty_session_record)
            s = _merge_turn(s, session_id, turn)
            agent._session_metrics[session_id] = copy.deepcopy(s)
            return copy.deepcopy(s)

    def get_session_metrics(session_id: str) -> Optional[dict]:
        with agent._metrics_lock:
            if session_id in agent._session_metrics:
                return copy.deepcopy(agent._session_metrics[session_id])
            row = _get_item(session_id)
            raw_m = row.get("metrics")
            if not raw_m:
                return None
            rec = _parse_metrics(raw_m, session_id, lambda _: {})
            if not rec:
                return None
            agent._session_metrics[session_id] = copy.deepcopy(rec)
            return copy.deepcopy(rec)

    agent._update_session_metrics = _update_session_metrics
    agent.get_session_metrics = get_session_metrics
    print("[Startup] Session metrics patched (DynamoDB).", flush=True)
