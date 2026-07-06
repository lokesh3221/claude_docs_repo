
from __future__ import annotations

import json
import urllib.request

import boto3

_sm = boto3.client("secretsmanager")

def _send_response(event, context, status: str, physical_id: str, reason: str | None = None) -> None:
    body = json.dumps(
        {
            "Status": status,
            "Reason": reason or f"See CloudWatch Log Stream: {context.log_stream_name}",
            "PhysicalResourceId": physical_id,
            "StackId": event["StackId"],
            "RequestId": event["RequestId"],
            "LogicalResourceId": event["LogicalResourceId"],
            "NoEcho": False,
            "Data": {},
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

    print(
        f"RequestType={event.get('RequestType')} "
        f"LogicalResourceId={event.get('LogicalResourceId')} "
        f"StackId={event.get('StackId', '')[:80]}"
    )
    request_type = event["RequestType"]
    props = event["ResourceProperties"]
    secret_arn = props["SecretArn"]
    origins = props["AllowedOrigins"]
    physical_id = f"origins-{origins}"

    if request_type == "Delete":
        _send_response(event, context, "SUCCESS", physical_id)
        return

    try:
        current = json.loads(_sm.get_secret_value(SecretId=secret_arn)["SecretString"])
        current["RCA_ALLOWED_ORIGINS"] = origins
        _sm.put_secret_value(SecretId=secret_arn, SecretString=json.dumps(current))
        _send_response(event, context, "SUCCESS", physical_id)
    except Exception as exc:
        _send_response(event, context, "FAILED", physical_id, reason=str(exc)[:4096])
