
from __future__ import annotations

import json
import time
import urllib.request

import boto3

codebuild = boto3.client("codebuild")

def _build_failure_summary(build: dict) -> str:
    parts: list[str] = []
    st = build.get("buildStatus")
    if st:
        parts.append(f"buildStatus={st}")
    sr = build.get("statusReason")
    if sr:
        parts.append(sr)
    for phase in build.get("phases") or []:
        ps = phase.get("phaseStatus") or ""
        if ps in ("FAILED", "CLIENT_ERROR", "SYSTEM_ERROR", "FAULT"):
            ptype = phase.get("phaseType") or "?"
            msgs = [
                c.get("message")
                for c in (phase.get("contexts") or [])
                if c.get("message")
            ]
            parts.append(f"{ptype}:{ps} " + ("; ".join(msgs) if msgs else ""))
    return " | ".join(parts) if parts else "(no detail from batch_get_builds)"

def _send_response(event, context, status: str, data: dict, reason: str | None = None) -> None:
    body = json.dumps(
        {
            "Status": status,
            "Reason": reason or f"See CloudWatch Log Stream: {context.log_stream_name}",
            "PhysicalResourceId": data.get(
                "PhysicalResourceId",
                event.get("PhysicalResourceId", event["LogicalResourceId"]),
            ),
            "StackId": event["StackId"],
            "RequestId": event["RequestId"],
            "LogicalResourceId": event["LogicalResourceId"],
            "NoEcho": False,
            "Data": data,
        }
    ).encode("utf-8")
    req = urllib.request.Request(
        url=event["ResponseURL"],
        data=body,
        method="PUT",
        headers={"Content-Type": "", "Content-Length": str(len(body))},
    )
    urllib.request.urlopen(req)

def handler(event, context):
    request_type = event["RequestType"]
    props = event["ResourceProperties"]

    if request_type == "Delete":
        _send_response(event, context, "SUCCESS", {"PhysicalResourceId": props.get("ProjectName", "deleted")})
        return

    project_name = props["ProjectName"]
    wait = str(props.get("WaitForCompletion", "true")).lower() == "true"
    source_hash = props.get("SourceHash", "unknown")
    physical_id = f"{project_name}-{source_hash}"

    try:
        projects = codebuild.batch_get_projects(names=[project_name]).get("projects", [])
        if not projects:
            raise RuntimeError(f"CodeBuild project not found: {project_name}")

        hash_prefix = source_hash[:12]
        recent = codebuild.list_builds_for_project(
            projectName=project_name, sortOrder="DESCENDING"
        )
        for build_id in (recent.get("ids") or [])[:5]:
            builds = codebuild.batch_get_builds(ids=[build_id]).get("builds", [])
            if not builds:
                continue
            b = builds[0]
            env = b.get("environment", {}).get("environmentVariables") or []
            image_uri = next((v.get("value") for v in env if v.get("name") == "IMAGE_URI"), "")
            if b.get("buildStatus") == "SUCCEEDED" and hash_prefix in image_uri:
                print(f"Reusing successful build {build_id} for hash {hash_prefix}")
                _send_response(
                    event,
                    context,
                    "SUCCESS",
                    {"BuildId": build_id, "PhysicalResourceId": physical_id, "Reused": True},
                )
                return

        build = codebuild.start_build(projectName=project_name)["build"]
        build_id = build["id"]
        print(f"Started build {build_id}")

        if not wait:
            _send_response(
                event,
                context,
                "SUCCESS",
                {"BuildId": build_id, "PhysicalResourceId": physical_id},
            )
            return

        deadline = time.time() + max(30, (context.get_remaining_time_in_millis() / 1000) - 30)
        while time.time() < deadline:
            b = codebuild.batch_get_builds(ids=[build_id])["builds"][0]
            status = b["buildStatus"]
            print(f"Build {build_id} status={status}")
            if status == "SUCCEEDED":
                _send_response(
                    event,
                    context,
                    "SUCCESS",
                    {"BuildId": build_id, "PhysicalResourceId": physical_id},
                )
                return
            if status in ("FAILED", "FAULT", "STOPPED", "TIMED_OUT"):
                detail = _build_failure_summary(b)
                raise RuntimeError(f"CodeBuild {build_id} ended with {status}. {detail}")
            time.sleep(15)

        b = codebuild.batch_get_builds(ids=[build_id])["builds"][0]
        detail = _build_failure_summary(b)
        raise RuntimeError(
            f"Lambda timed out waiting for CodeBuild {build_id} (still {b.get('buildStatus')}). {detail}"
        )

    except Exception as exc:
        print(f"ERROR: {exc}")
        err = str(exc)
        _send_response(
            event,
            context,
            "FAILED",
            {"Error": err, "PhysicalResourceId": physical_id},
            reason=err[:4096],
        )
