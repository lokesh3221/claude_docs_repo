from __future__ import annotations

import json
import os
import time
from datetime import datetime, timezone
from typing import Any

import boto3
from botocore.exceptions import ClientError

TABLE_NAME: str = os.environ.get("CHAT_HISTORY_TABLE_NAME", "")
TTL_SECONDS: int = int(os.environ.get("CHAT_HISTORY_TTL_SECONDS", str(7 * 24 * 3600)))
_REGION: str = os.environ.get("AWS_REGION", "ap-south-1")

_dynamo_table = None

def _table():
    global _dynamo_table
    if _dynamo_table is None and TABLE_NAME:
        _dynamo_table = boto3.resource("dynamodb", region_name=_REGION).Table(TABLE_NAME)
    return _dynamo_table

class DynamoSessionDict(dict):

    def get(self, key: str, default: Any = None) -> Any:
        tbl = _table()
        if tbl is None:
            return super().get(key, default)
        try:
            resp = tbl.get_item(Key={"session_id": key})
            item = resp.get("Item")
            if item is None:
                return default
            raw = item.get("messages", "[]")
            messages = json.loads(raw) if isinstance(raw, str) else raw
            super().__setitem__(key, messages)
            return messages
        except ClientError as exc:
            print(f"[DDB] get_item failed for {key}: {exc}", flush=True)
            return super().get(key, default)

    def __setitem__(self, key: str, value: Any) -> None:
        super().__setitem__(key, value)

        tbl = _table()
        if tbl is None:
            return

        now = datetime.now(timezone.utc).isoformat()
        exp = int(time.time()) + TTL_SECONDS
        try:
            tbl.update_item(
                Key={"session_id": key},
                UpdateExpression="SET messages = :m, last_updated = :lu, #ttl = :ttl",
                ExpressionAttributeNames={"#ttl": "ttl"},
                ExpressionAttributeValues={
                    ":m": json.dumps(value),
                    ":lu": now,
                    ":ttl": exp,
                },
            )
        except ClientError as exc:
            print(f"[DDB] update_item failed for {key}: {exc}", flush=True)
