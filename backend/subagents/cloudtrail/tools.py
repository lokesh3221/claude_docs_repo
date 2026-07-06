from __future__ import annotations

import json
import os
import time
from datetime import datetime, timedelta, timezone
from functools import lru_cache
from pathlib import Path
from typing import Optional

import boto3
import yaml
from strands import tool

_REGION = os.environ.get("AWS_REGION", "ap-south-1")
_INSIGHTS_TIMEOUT_SECONDS = int(os.environ.get("CW_INSIGHTS_TIMEOUT_SECONDS", "60"))
_APP_CONTEXT_PATH = Path(__file__).resolve().parent.parent.parent / "app_context.yaml"
_TIME_UNITS = {"m": 60, "h": 3600, "d": 86400}

@lru_cache(maxsize=1)
def _load_app_context() -> dict:
    if not _APP_CONTEXT_PATH.exists():
        return {}
    return yaml.safe_load(_APP_CONTEXT_PATH.read_text(encoding="utf-8")) or {}

def _trail_name() -> Optional[str]:
    return _load_app_context().get("application", {}).get("cloudtrail_trail_name") or None

def _cloudtrail_log_group() -> Optional[str]:
    lg = _load_app_context().get("application", {}).get("cloudtrail_log_group") or ""
    return lg.strip() or None

def _ct_client():
    return boto3.client("cloudtrail", region_name=_REGION)

def _logs_client():
    return boto3.client("logs", region_name=_REGION)

def _parse_time_frame(s: str) -> int:
    s = s.strip().lower()
    if not s or s[-1] not in _TIME_UNITS:
        raise ValueError(f"invalid time_frame {s!r}; expected <N><m|h|d>")
    return int(s[:-1]) * _TIME_UNITS[s[-1]]

def _short(s: str, n: int = 240) -> str:
    s = " ".join(s.split())
    return s if len(s) <= n else s[: n - 1] + "…"

@tool
def lookup_events(
    resource_name: Optional[str] = None,
    event_name: Optional[str] = None,
    time_frame: str = "6h",
    max_results: int = 20,
) -> str:
    print(
        f"[CT] lookup_events | resource={resource_name} event={event_name} "
        f"time_frame={time_frame}",
        flush=True,
    )
    if not resource_name and not event_name:
        return json.dumps({"error": "Must specify resource_name or event_name"})

    try:
        seconds = _parse_time_frame(time_frame)
        end_time = datetime.now(timezone.utc)
        start_time = end_time - timedelta(seconds=seconds)

        if resource_name:
            attrs = [{"AttributeKey": "ResourceName", "AttributeValue": resource_name}]
        else:
            attrs = [{"AttributeKey": "EventName", "AttributeValue": event_name}]

        client = _ct_client()
        events: list[dict] = []
        next_token = None
        while len(events) < max_results:
            kwargs = {
                "LookupAttributes": attrs,
                "StartTime": start_time,
                "EndTime": end_time,
                "MaxResults": min(50, max_results - len(events)),
            }
            if next_token:
                kwargs["NextToken"] = next_token
            resp = client.lookup_events(**kwargs)
            for ev in resp.get("Events", []):
                payload = json.loads(ev.get("CloudTrailEvent") or "{}")
                user_identity = payload.get("userIdentity") or {}
                resources = ev.get("Resources") or []
                events.append(
                    {
                        "event_time": ev["EventTime"].isoformat() if ev.get("EventTime") else None,
                        "event_name": ev.get("EventName"),
                        "event_source": ev.get("EventSource"),
                        "username": ev.get("Username"),
                        "user_arn": user_identity.get("arn"),
                        "source_ip": payload.get("sourceIPAddress"),
                        "aws_region": payload.get("awsRegion"),
                        "resource_name": resources[0].get("ResourceName") if resources else resource_name,
                        "resource_type": resources[0].get("ResourceType") if resources else None,
                        "error_code": payload.get("errorCode"),
                        "error_message": payload.get("errorMessage"),
                        "request_parameters_summary": _short(
                            json.dumps(payload.get("requestParameters") or {}), 200
                        ),
                        "read_only": payload.get("readOnly"),
                    }
                )
                if len(events) >= max_results:
                    break
            next_token = resp.get("NextToken")
            if not next_token:
                break

        print(f"[CT]   returned {len(events)} event(s)", flush=True)
        return json.dumps({"event_count": len(events), "events": events}, default=str)
    except Exception as exc:  # noqa: BLE001
        print(f"[CT]   FAILED: {type(exc).__name__}: {exc}", flush=True)
        return json.dumps({"error": f"{type(exc).__name__}: {exc}"})

@tool
def get_trail_status(trail_name: Optional[str] = None) -> str:
    name = trail_name or _trail_name()
    print(f"[CT] get_trail_status | trail={name}", flush=True)
    try:
        client = _ct_client()
        if not name:
            trails = client.describe_trails().get("trailList") or []
            if not trails:
                return json.dumps({"error": "No CloudTrail trails configured in this account"})
            name = trails[0].get("Name") or trails[0].get("TrailARN")
            print(f"[CT]   discovered trail={name}", flush=True)

        status = client.get_trail_status(Name=name)
        ldt = status.get("LatestDeliveryTime")
        lcwl = status.get("LatestCloudWatchLogsDeliveryTime")
        slt = status.get("StartLoggingTime")
        result = {
            "trail_name": name,
            "is_logging": status.get("IsLogging"),
            "latest_delivery_time": ldt.isoformat() if ldt else None,
            "latest_delivery_error": status.get("LatestDeliveryError"),
            "latest_cloudwatch_logs_delivery_time": lcwl.isoformat() if lcwl else None,
            "latest_cloudwatch_logs_delivery_error": status.get("LatestCloudWatchLogsDeliveryError"),
            "start_logging_time": slt.isoformat() if slt else None,
        }
        print(
            f"[CT]   is_logging={result['is_logging']} "
            f"latest_delivery={result['latest_delivery_time']}",
            flush=True,
        )
        return json.dumps(result, default=str)
    except Exception as exc:  # noqa: BLE001
        print(f"[CT]   FAILED: {type(exc).__name__}: {exc}", flush=True)
        return json.dumps({"error": f"{type(exc).__name__}: {exc}"})

@tool
def query_cloudtrail_logs(
    query: str,
    time_frame: str = "1h",
    limit: int = 50,
) -> str:

    log_group = _cloudtrail_log_group()
    if not log_group:
        return json.dumps(
            {
                "status": "not_configured",
                "message": (
                    "CloudTrail is not delivering to CloudWatch Logs in this account. "
                    "Use lookup_events for change detection. To enable Logs Insights "
                    "queries on CloudTrail, configure the trail's "
                    "CloudWatchLogsLogGroupArn and set application.cloudtrail_log_group "
                    "in app_context.yaml."
                ),
            }
        )

    print(f"[CT-Query] log_group={log_group} time_frame={time_frame}", flush=True)
    print(f"[CT-Query]   query={_short(query)}", flush=True)

    t0 = time.time()
    try:
        seconds = _parse_time_frame(time_frame)
        end = int(time.time())
        start = end - seconds

        client = _logs_client()
        started = client.start_query(
            logGroupIdentifiers=[log_group],
            startTime=start,
            endTime=end,
            queryString=query,
            limit=limit,
        )
        qid = started["queryId"]

        deadline = time.time() + _INSIGHTS_TIMEOUT_SECONDS
        status = "Running"
        resp: dict = {}
        while time.time() < deadline:
            resp = client.get_query_results(queryId=qid)
            status = resp.get("status", "Running")
            if status in ("Complete", "Failed", "Cancelled", "Timeout"):
                break
            time.sleep(1)

        if status != "Complete":
            print(
                f"[CT-Query]   status={status} elapsed={time.time()-t0:.1f}s",
                flush=True,
            )
            return json.dumps({"status": status, "error": resp.get("error", "")})

        rows = [{f["field"]: f["value"] for f in row} for row in resp.get("results", [])[:limit]]
        stats = resp.get("statistics", {})
        print(
            f"[CT-Query]   complete | rows={len(rows)} "
            f"bytes_scanned={stats.get('bytesScanned')} "
            f"elapsed={time.time()-t0:.1f}s",
            flush=True,
        )
        return json.dumps(
            {"status": "Complete", "row_count": len(rows), "rows": rows, "stats": stats},
            default=str,
        )
    except Exception as exc:  # noqa: BLE001
        print(f"[CT-Query]   FAILED: {type(exc).__name__}: {exc}", flush=True)
        return json.dumps({"status": "Failed", "error": f"{type(exc).__name__}: {exc}"})
