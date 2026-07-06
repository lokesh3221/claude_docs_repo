from __future__ import annotations

import json
import os
import time
from datetime import datetime, timezone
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
_LARGE_LOG_GROUP_GB = 10.0

@lru_cache(maxsize=1)
def _load_app_context() -> dict:
    if not _APP_CONTEXT_PATH.exists():
        return {}
    return yaml.safe_load(_APP_CONTEXT_PATH.read_text(encoding="utf-8")) or {}

def _ec2_client():
    return boto3.client("ec2", region_name=_REGION)

def _lambda_client():
    return boto3.client("lambda", region_name=_REGION)

def _rds_client():
    return boto3.client("rds", region_name=_REGION)

@lru_cache(maxsize=8)
def _discover_flow_log_group(vpc_id: str) -> Optional[str]:
    try:
        resp = _ec2_client().describe_flow_logs(
            Filter=[{"Name": "resource-id", "Values": [vpc_id]}]
        )
    except Exception as exc:
        print(f"[VPC] DescribeFlowLogs failed for {vpc_id}: {exc}", flush=True)
        return None

    candidates = [
        fl
        for fl in resp.get("FlowLogs", [])
        if (fl.get("LogDestinationType") or "").lower() == "cloud-watch-logs"
        and (fl.get("FlowLogStatus") or "").upper() == "ACTIVE"
    ]
    if not candidates:
        return None

    log_group = (candidates[0].get("LogGroupName") or "").strip()
    return log_group or None

def _flow_log_group() -> Optional[str]:
    cfg = _load_app_context().get("application", {})
    explicit = (cfg.get("vpc_flow_log_group") or "").strip()
    if explicit:
        return explicit
    vpc_id = (cfg.get("vpc_id") or "").strip()
    if not vpc_id:
        return None
    return _discover_flow_log_group(vpc_id)

def _vpc_id() -> Optional[str]:
    vid = (_load_app_context().get("application", {}).get("vpc_id") or "").strip()
    return vid or None

def _parse_time_frame(s: str) -> int:
    s = s.strip().lower()
    if not s or s[-1] not in _TIME_UNITS:
        raise ValueError(f"invalid time_frame {s!r}; expected <N><m|h|d>")
    return int(s[:-1]) * _TIME_UNITS[s[-1]]

def _logs_client():
    return boto3.client("logs", region_name=_REGION)

def _cw_client():
    return boto3.client("cloudwatch", region_name=_REGION)

def _short(s: str, n: int = 240) -> str:
    s = " ".join(s.split())
    return s if len(s) <= n else s[: n - 1] + "…"

def _not_configured() -> str:
    vpc_id = _vpc_id()
    if vpc_id:
        msg = (
            f"VPC {vpc_id} has no ACTIVE flow log delivering to CloudWatch Logs. "
            f"Create one with log_destination_type=cloud-watch-logs, or set "
            f"application.vpc_flow_log_group in app_context.yaml to override "
            f"discovery."
        )
    else:
        msg = (
            "Neither application.vpc_id nor application.vpc_flow_log_group is "
            "set in app_context.yaml — the network layer cannot be examined."
        )
    return json.dumps({"status": "not_configured", "message": msg})

@tool
def describe_flow_log_group() -> str:
    log_group = _flow_log_group()
    if not log_group:
        print("[VPC] describe_flow_log_group | not configured", flush=True)
        return _not_configured()

    print(f"[VPC] describe_flow_log_group | {log_group}", flush=True)
    try:
        client = _logs_client()
        resp = client.describe_log_groups(logGroupNamePrefix=log_group, limit=1)
        groups = resp.get("logGroups", [])
        if not groups:
            return json.dumps(
                {"status": "not_configured", "message": f"Log group not found: {log_group}"}
            )
        g = groups[0]
        stored_bytes = g.get("storedBytes", 0)
        stored_gb = round(stored_bytes / (1024 ** 3), 4)
        result: dict = {
            "log_group_name": g.get("logGroupName"),
            "log_group_arn": g.get("arn"),
            "stored_bytes": stored_bytes,
            "stored_gb": stored_gb,
            "retention_days": g.get("retentionInDays"),
            "creation_time": g.get("creationTime"),
        }
        if stored_gb > _LARGE_LOG_GROUP_GB:
            result["warning"] = (
                f"Large log group ({stored_gb:.1f} GB). Use narrow time windows "
                "and specific IP/port filters to control query cost."
            )
        retention = result["retention_days"]
        retention_str = f"{retention}d" if retention is not None else "infinite"
        print(
            f"[VPC]   stored={stored_gb:.4f} GB retention={retention_str}",
            flush=True,
        )
        return json.dumps(result, default=str)
    except Exception as exc:  # noqa: BLE001
        print(f"[VPC]   FAILED: {type(exc).__name__}: {exc}", flush=True)
        return json.dumps({"error": f"{type(exc).__name__}: {exc}"})

@tool
def get_flow_volume_profile(time_frame: str = "1h") -> str:
    log_group = _flow_log_group()
    if not log_group:
        return _not_configured()

    print(f"[VPC] get_flow_volume_profile | {log_group} | {time_frame}", flush=True)
    try:
        seconds = _parse_time_frame(time_frame)
        end_time = datetime.now(timezone.utc)
        start_time = datetime.fromtimestamp(end_time.timestamp() - seconds, tz=timezone.utc)

        if seconds <= 3600:
            period = 60
        elif seconds <= 21600:
            period = 300
        else:
            period = 3600

        dims = [{"Name": "LogGroupName", "Value": log_group}]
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
            f"[VPC]   bins={len(bins)} total_gb={total_gb} peak_mult={peak_multiplier}",
            flush=True,
        )
        return json.dumps(result, default=str)
    except Exception as exc:  # noqa: BLE001
        print(f"[VPC]   FAILED: {type(exc).__name__}: {exc}", flush=True)
        return json.dumps({"error": f"{type(exc).__name__}: {exc}"})

@tool
def query_flow_logs(
    query: str,
    time_frame: str = "1h",
    limit: int = 50,
) -> str:
    log_group = _flow_log_group()
    if not log_group:
        return _not_configured()

    print(f"[VPC-Query] log_group={log_group} time_frame={time_frame}", flush=True)
    print(f"[VPC-Query]   query={_short(query)}", flush=True)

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
                f"[VPC-Query]   status={status} elapsed={time.time()-t0:.1f}s",
                flush=True,
            )
            return json.dumps({"status": status, "error": resp.get("error", "")})

        rows = [{f["field"]: f["value"] for f in row} for row in resp.get("results", [])[:limit]]
        stats = resp.get("statistics", {})
        print(
            f"[VPC-Query]   complete | rows={len(rows)} "
            f"bytes_scanned={stats.get('bytesScanned')} "
            f"elapsed={time.time()-t0:.1f}s",
            flush=True,
        )
        return json.dumps(
            {"status": "Complete", "row_count": len(rows), "rows": rows, "stats": stats},
            default=str,
        )
    except Exception as exc:  # noqa: BLE001
        print(f"[VPC-Query]   FAILED: {type(exc).__name__}: {exc}", flush=True)
        return json.dumps({"status": "Failed", "error": f"{type(exc).__name__}: {exc}"})

def _lookup_lambda_network(resource_name: str) -> dict:
    cfg = _lambda_client().get_function_configuration(FunctionName=resource_name)
    vpc = cfg.get("VpcConfig") or {}
    subnet_ids = list(vpc.get("SubnetIds") or [])
    sg_ids = list(vpc.get("SecurityGroupIds") or [])
    if not subnet_ids and not sg_ids:
        return {"network_attached": False}

    enis: list[dict] = []
    if sg_ids:
        try:
            resp = _ec2_client().describe_network_interfaces(
                Filters=[
                    {"Name": "group-id", "Values": sg_ids},
                    {"Name": "interface-type", "Values": ["lambda"]},
                ]
            )
            for ni in resp.get("NetworkInterfaces", []):
                enis.append(
                    {
                        "eni_id": ni.get("NetworkInterfaceId"),
                        "private_ip": ni.get("PrivateIpAddress"),
                        "subnet_id": ni.get("SubnetId"),
                        "status": ni.get("Status"),
                    }
                )
        except Exception as exc:
            print(f"[VPC] DescribeNetworkInterfaces failed: {exc}", flush=True)

    return {
        "network_attached": True,
        "subnet_ids": subnet_ids,
        "security_group_ids": sg_ids,
        "enis": enis,
        "private_ips": sorted({e["private_ip"] for e in enis if e.get("private_ip")}),
    }

def _lookup_aurora_network(resource_name: str) -> dict:
    rds = _rds_client()
    clusters = rds.describe_db_clusters(DBClusterIdentifier=resource_name).get("DBClusters", [])
    if not clusters:
        return {"network_attached": False}
    cluster = clusters[0]

    sg_ids = [g["VpcSecurityGroupId"] for g in cluster.get("VpcSecurityGroups", []) if g.get("VpcSecurityGroupId")]
    instance_ids = [m["DBInstanceIdentifier"] for m in cluster.get("DBClusterMembers", []) if m.get("DBInstanceIdentifier")]

    subnet_ids: list[str] = []
    private_ips: list[str] = []
    if instance_ids:
        instances = rds.describe_db_instances(
            Filters=[{"Name": "db-instance-id", "Values": instance_ids}]
        ).get("DBInstances", [])
        for inst in instances:
            subnets = (inst.get("DBSubnetGroup") or {}).get("Subnets") or []
            for s in subnets:
                sid = s.get("SubnetIdentifier")
                if sid and sid not in subnet_ids:
                    subnet_ids.append(sid)
            ep = inst.get("Endpoint") or {}
            addr = ep.get("Address") or ""
            if addr:
                private_ips.append(addr)

    return {
        "network_attached": True,
        "endpoint": (cluster.get("Endpoint") or ""),
        "port": cluster.get("Port"),
        "subnet_ids": subnet_ids,
        "security_group_ids": sg_ids,
        "endpoints": sorted(set(private_ips)),
    }

@tool
def get_service_network_context(service_names: list[str]) -> str:
    print(f"[VPC] get_service_network_context | services={service_names}", flush=True)
    services = (_load_app_context().get("services") or {})
    out: list[dict] = []

    for name in service_names:
        svc = services.get(name)
        if not svc:
            out.append({"service": name, "error": "not_in_app_context"})
            continue

        svc_type = (svc.get("type") or "").lower()
        resource_name = svc.get("resource_name") or ""
        entry: dict = {"service": name, "type": svc_type, "resource_name": resource_name}

        try:
            if svc_type == "compute":
                entry.update(_lookup_lambda_network(resource_name))
            elif svc_type == "database" and "rds" in (svc.get("description") or "").lower():
                entry.update(_lookup_aurora_network(resource_name))
            elif svc_type == "database" and resource_name and "aurora" in resource_name.lower():
                entry.update(_lookup_aurora_network(resource_name))
            else:
                entry["network_attached"] = False
                entry["reason"] = f"type={svc_type!r} not VPC-attached or unsupported"
        except Exception as exc:
            entry["error"] = f"{type(exc).__name__}: {exc}"

        out.append(entry)

    print(f"[VPC]   resolved {len(out)} entries", flush=True)
    return json.dumps({"services": out}, default=str)
