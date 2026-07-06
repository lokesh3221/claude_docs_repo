from __future__ import annotations

import json
import os
import time
from datetime import datetime, timezone

import boto3
from strands import tool

_INSIGHTS_TIMEOUT_SECONDS = int(os.environ.get("CW_INSIGHTS_TIMEOUT_SECONDS", "60"))

_TIME_UNITS = {"m": 60, "h": 3600, "d": 86400, "w": 604800}

def _logs_client():
    region = os.environ.get("AWS_REGION", "ap-south-1")
    return boto3.client("logs", region_name=region)

def _cw_client():
    region = os.environ.get("AWS_REGION", "ap-south-1")
    return boto3.client("cloudwatch", region_name=region)

def _parse_time_frame(s: str) -> int:
    s = s.strip().lower()
    if not s or s[-1] not in _TIME_UNITS:
        raise ValueError(f"invalid time_frame {s!r}; expected <N><m|h|d|w>")
    return int(s[:-1]) * _TIME_UNITS[s[-1]]

def _short(s: str, n: int = 240) -> str:
    s = " ".join(s.split())
    return s if len(s) <= n else s[: n - 1] + "…"

@tool
def run_logs_insights_query(
    log_group_arn: str,
    query: str,
    time_frame: str = "1h",
    limit: int = 100,
) -> str:
    print(
        f"[CW-Query] log_group={log_group_arn} | time_frame={time_frame} | limit={limit}",
        flush=True,
    )
    print(f"[CW-Query]   query={_short(query)}", flush=True)

    t0 = time.time()
    try:
        end = int(time.time())
        start = end - _parse_time_frame(time_frame)

        client = _logs_client()
        started = client.start_query(
            logGroupIdentifiers=[log_group_arn],
            startTime=start,
            endTime=end,
            queryString=query,
            limit=limit,
        )
        qid = started["queryId"]
        print(f"[CW-Query]   queryId={qid} window=[{start}, {end}]", flush=True)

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
            err = resp.get("error", "")
            print(
                f"[CW-Query]   status={status} elapsed={time.time()-t0:.1f}s err={err!r}",
                flush=True,
            )
            return json.dumps({"status": status, "error": err})

        rows = [
            {f["field"]: f["value"] for f in row}
            for row in resp.get("results", [])[:limit]
        ]
        stats = resp.get("statistics", {})
        print(
            f"[CW-Query]   complete | rows={len(rows)} "
            f"records_scanned={stats.get('recordsScanned')} "
            f"bytes_scanned={stats.get('bytesScanned')} "
            f"elapsed={time.time()-t0:.1f}s",
            flush=True,
        )
        return json.dumps(
            {
                "status": "Complete",
                "row_count": len(rows),
                "rows": rows,
                "stats": stats,
            },
            default=str,
        )
    except Exception as exc:  # noqa: BLE001
        print(f"[CW-Query]   FAILED: {type(exc).__name__}: {exc}", flush=True)
        return json.dumps({"status": "Failed", "error": f"{type(exc).__name__}: {exc}"})

@tool
def list_recent_log_streams(log_group_arn: str, limit: int = 10) -> str:
    print(f"[CW-Streams] log_group={log_group_arn} | limit={limit}", flush=True)
    try:
        client = _logs_client()
        resp = client.describe_log_streams(
            logGroupIdentifier=log_group_arn,
            orderBy="LastEventTime",
            descending=True,
            limit=limit,
        )
        streams = [
            {
                "logStreamName": s.get("logStreamName"),
                "lastEventTimestamp": s.get("lastEventTimestamp"),
                "firstEventTimestamp": s.get("firstEventTimestamp"),
            }
            for s in resp.get("logStreams", [])
        ]
        print(f"[CW-Streams]   returned {len(streams)} stream(s)", flush=True)
        return json.dumps({"streams": streams}, default=str)
    except Exception as exc:  # noqa: BLE001
        print(f"[CW-Streams]   FAILED: {type(exc).__name__}: {exc}", flush=True)
        return json.dumps({"error": f"{type(exc).__name__}: {exc}"})

@tool
def describe_log_group(log_group_name: str) -> str:
    print(f"[CW-Recon] describe_log_group | {log_group_name}", flush=True)
    try:
        client = _logs_client()
        resp = client.describe_log_groups(
            logGroupNamePrefix=log_group_name,
            limit=1,
        )
        groups = resp.get("logGroups", [])
        if not groups:
            return json.dumps({"error": f"Log group not found: {log_group_name}"})

        g = groups[0]
        stored_bytes = g.get("storedBytes", 0)
        result = {
            "log_group_name": g.get("logGroupName"),
            "log_group_arn": g.get("arn"),
            "stored_bytes": stored_bytes,
            "stored_gb": round(stored_bytes / (1024 ** 3), 4),
            "retention_days": g.get("retentionInDays"),
            "creation_time": g.get("creationTime"),
            "metric_filter_count": g.get("metricFilterCount", 0),
        }
        retention = result["retention_days"]
        retention_str = f"{retention}d" if retention is not None else "infinite"
        print(
            f"[CW-Recon]   stored={result['stored_gb']:.4f} GB retention={retention_str}",
            flush=True,
        )
        return json.dumps(result, default=str)
    except Exception as exc:  # noqa: BLE001
        print(f"[CW-Recon]   FAILED: {type(exc).__name__}: {exc}", flush=True)
        return json.dumps({"error": f"{type(exc).__name__}: {exc}"})

@tool
def get_volume_profile(log_group_name: str, time_frame: str = "1h") -> str:
    print(
        f"[CW-Recon] get_volume_profile | {log_group_name} | {time_frame}",
        flush=True,
    )
    try:
        seconds = _parse_time_frame(time_frame)
        end_time = datetime.now(timezone.utc)
        start_time = datetime.fromtimestamp(
            end_time.timestamp() - seconds, tz=timezone.utc
        )

        if seconds <= 3600:
            period = 60
        elif seconds <= 21600:
            period = 300
        else:
            period = 3600

        dims = [{"Name": "LogGroupName", "Value": log_group_name}]
        client = _cw_client()
        resp = client.get_metric_data(
            MetricDataQueries=[
                {
                    "Id": "incoming_bytes",
                    "MetricStat": {
                        "Metric": {
                            "Namespace": "AWS/Logs",
                            "MetricName": "IncomingBytes",
                            "Dimensions": dims,
                        },
                        "Period": period,
                        "Stat": "Sum",
                    },
                },
                {
                    "Id": "incoming_events",
                    "MetricStat": {
                        "Metric": {
                            "Namespace": "AWS/Logs",
                            "MetricName": "IncomingLogEvents",
                            "Dimensions": dims,
                        },
                        "Period": period,
                        "Stat": "Sum",
                    },
                },
            ],
            StartTime=start_time,
            EndTime=end_time,
            ScanBy="TimestampAscending",
        )

        bytes_data: dict = {}
        events_data: dict = {}
        for r in resp.get("MetricDataResults", []):
            ts_list = r.get("Timestamps", [])
            vals = r.get("Values", [])
            if r["Id"] == "incoming_bytes":
                bytes_data = dict(zip(ts_list, vals))
            elif r["Id"] == "incoming_events":
                events_data = dict(zip(ts_list, vals))

        all_ts = sorted(set(list(bytes_data.keys()) + list(events_data.keys())))
        bins = [
            {
                "timestamp": ts.isoformat(),
                "incoming_bytes": int(bytes_data.get(ts, 0)),
                "incoming_events": int(events_data.get(ts, 0)),
            }
            for ts in all_ts
        ]

        total_bytes = sum(b["incoming_bytes"] for b in bins)
        total_gb = round(total_bytes / (1024 ** 3), 6)
        peak_bin = max(bins, key=lambda b: b["incoming_bytes"]) if bins else None
        nonzero = [b["incoming_bytes"] for b in bins if b["incoming_bytes"] > 0]
        baseline_avg = sum(nonzero) / len(nonzero) if nonzero else 0
        peak_multiplier = (
            round(peak_bin["incoming_bytes"] / baseline_avg, 1)
            if peak_bin and baseline_avg > 0
            else 0
        )

        result = {
            "bins": bins,
            "total_bytes_in_window": total_bytes,
            "total_gb_in_window": total_gb,
            "peak_bin": peak_bin,
            "baseline_avg_bytes": round(baseline_avg),
            "peak_multiplier": peak_multiplier,
            "bin_count": len(bins),
            "period_seconds": period,
        }
        print(
            f"[CW-Recon]   bins={len(bins)} total_gb={total_gb} "
            f"peak_mult={peak_multiplier}",
            flush=True,
        )
        return json.dumps(result, default=str)
    except Exception as exc:  # noqa: BLE001
        print(f"[CW-Recon]   FAILED: {type(exc).__name__}: {exc}", flush=True)
        return json.dumps({"error": f"{type(exc).__name__}: {exc}"})

@tool
def detect_log_type(log_group_arn: str) -> str:
    print(f"[CW-Recon] detect_log_type | {log_group_arn}", flush=True)
    try:
        client = _logs_client()
        resp = client.filter_log_events(
            logGroupIdentifier=log_group_arn,
            limit=5,
            interleaved=True,
        )
        sample_lines = [e.get("message", "")[:500] for e in resp.get("events", [])]

        if not sample_lines:
            return json.dumps(
                {
                    "detected_type": "generic",
                    "confidence": "low",
                    "sample_lines": [],
                    "reason": "No log events found",
                }
            )

        joined = " ".join(sample_lines)
        joined_lower = joined.lower()

        if '"eventSource"' in joined and '"eventName"' in joined:
            detected, confidence = "cloudtrail", (
                "high" if '"eventVersion"' in joined else "medium"
            )
        elif sum(
            1 for kw in ("srcaddr", "dstaddr", "srcport", "dstport", "action")
            if kw in joined_lower
        ) >= 3:
            detected, confidence = "vpc_flow", "high"
        elif any(
            "START RequestId" in line or "REPORT RequestId" in line
            for line in sample_lines
        ):
            detected, confidence = "lambda", "high"
        elif any("RequestId" in line for line in sample_lines):
            detected, confidence = "lambda", "medium"
        elif '"httpMethod"' in joined and '"status"' in joined:
            detected, confidence = "api_gateway", (
                "high" if '"requestId"' in joined else "medium"
            )
        else:
            detected, confidence = "generic", "low"

        print(f"[CW-Recon]   type={detected} confidence={confidence}", flush=True)
        return json.dumps(
            {
                "detected_type": detected,
                "confidence": confidence,
                "sample_lines": sample_lines,
            }
        )
    except Exception as exc:  # noqa: BLE001
        print(f"[CW-Recon]   FAILED: {type(exc).__name__}: {exc}", flush=True)
        return json.dumps({"error": f"{type(exc).__name__}: {exc}"})

@tool
def estimate_query_cost(total_gb_in_window: float, num_queries: int = 1) -> str:
    cost_per_query = round(total_gb_in_window * 0.005, 6)
    total_cost = round(cost_per_query * num_queries, 6)

    if total_cost < 0.05:
        recommendation = "cheap"
    elif total_cost < 0.50:
        recommendation = "moderate"
    else:
        recommendation = (
            "expensive — narrow the time window to a spike period before querying"
        )

    print(
        f"[CW-Recon] estimate_cost | {total_gb_in_window:.4f} GB x {num_queries} "
        f"= ${total_cost:.4f} ({recommendation})",
        flush=True,
    )
    return json.dumps(
        {
            "estimated_gb_scanned": total_gb_in_window,
            "cost_per_query_usd": cost_per_query,
            "total_estimated_cost_usd": total_cost,
            "num_queries": num_queries,
            "recommendation": recommendation,
        }
    )

@tool
def get_metric_data(
    namespace: str,
    metric_name: str,
    dimensions: list[dict],
    stat: str = "Sum",
    period: int = 300,
    time_frame: str = "1h",
) -> str:
    print(
        f"[CW-Metric] {namespace}/{metric_name} | dims={dimensions} "
        f"| stat={stat} period={period} time_frame={time_frame}",
        flush=True,
    )
    try:
        seconds = _parse_time_frame(time_frame)
        end_time = datetime.now(timezone.utc)
        start_time = datetime.fromtimestamp(
            end_time.timestamp() - seconds, tz=timezone.utc
        )

        cw_dims = [{"Name": d["Name"], "Value": d["Value"]} for d in dimensions]
        client = _cw_client()
        resp = client.get_metric_data(
            MetricDataQueries=[
                {
                    "Id": "m1",
                    "MetricStat": {
                        "Metric": {
                            "Namespace": namespace,
                            "MetricName": metric_name,
                            "Dimensions": cw_dims,
                        },
                        "Period": period,
                        "Stat": stat,
                    },
                }
            ],
            StartTime=start_time,
            EndTime=end_time,
            ScanBy="TimestampAscending",
        )

        datapoints = []
        for r in resp.get("MetricDataResults", []):
            for ts, val in sorted(zip(r.get("Timestamps", []), r.get("Values", []))):
                datapoints.append({"timestamp": ts.isoformat(), "value": val})

        print(f"[CW-Metric]   datapoints={len(datapoints)}", flush=True)
        return json.dumps(
            {
                "metric": f"{namespace}/{metric_name}",
                "datapoints": datapoints,
                "stat_used": stat,
                "period_seconds": period,
                "datapoint_count": len(datapoints),
            },
            default=str,
        )
    except Exception as exc:  # noqa: BLE001
        print(f"[CW-Metric]   FAILED: {type(exc).__name__}: {exc}", flush=True)
        return json.dumps({"error": f"{type(exc).__name__}: {exc}"})

@tool
def get_active_alarms(
    alarm_name_prefix: str = "",
    state_value: str = "ALARM",
) -> str:
    print(
        f"[CW-Alarms] prefix={alarm_name_prefix!r} state={state_value}",
        flush=True,
    )
    try:
        client = _cw_client()
        kwargs: dict = {"StateValue": state_value}
        if alarm_name_prefix:
            kwargs["AlarmNamePrefix"] = alarm_name_prefix

        resp = client.describe_alarms(**kwargs)
        alarms = []
        for a in resp.get("MetricAlarms", []):
            ts = a.get("StateUpdatedTimestamp")
            alarms.append(
                {
                    "alarm_name": a.get("AlarmName"),
                    "metric_name": a.get("MetricName"),
                    "namespace": a.get("Namespace"),
                    "state_value": a.get("StateValue"),
                    "state_reason": a.get("StateReason"),
                    "state_updated_timestamp": ts.isoformat() if ts else None,
                    "threshold": a.get("Threshold"),
                    "comparison_operator": a.get("ComparisonOperator"),
                    "dimensions": [
                        {"Name": d["Name"], "Value": d["Value"]}
                        for d in a.get("Dimensions", [])
                    ],
                }
            )

        print(f"[CW-Alarms]   found {len(alarms)} alarm(s)", flush=True)
        return json.dumps({"alarm_count": len(alarms), "alarms": alarms}, default=str)
    except Exception as exc:  # noqa: BLE001
        print(f"[CW-Alarms]   FAILED: {type(exc).__name__}: {exc}", flush=True)
        return json.dumps({"error": f"{type(exc).__name__}: {exc}"})
