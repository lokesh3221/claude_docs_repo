from __future__ import annotations

import hashlib
import logging
import os

import boto3
from botocore.exceptions import ClientError

logger = logging.getLogger()
logger.setLevel(logging.INFO)

KB_ID = os.environ["KNOWLEDGE_BASE_ID"]
DS_ID = os.environ["DATA_SOURCE_ID"]
REGION = os.environ.get("AWS_REGION_NAME") or os.environ.get("AWS_REGION", "ap-south-1")

def _client_token(event) -> str:
    records = event.get("Records") or []
    if records:
        key = records[0].get("s3", {}).get("object", {}).get("key", "")
        etag = records[0].get("s3", {}).get("object", {}).get("eTag", "")
        raw = f"{key}:{etag}"
    else:
        raw = "manual"
    return hashlib.sha256(raw.encode()).hexdigest()[:32]

def _in_progress_job(client) -> dict | None:
    resp = client.list_ingestion_jobs(
        knowledgeBaseId=KB_ID,
        dataSourceId=DS_ID,
        maxResults=10,
    )
    for job in resp.get("ingestionJobSummaries") or []:
        if job.get("status") in ("STARTING", "IN_PROGRESS"):
            return job
    return None

def handler(event, context):
    records = event.get("Records") or []
    if records:
        key = records[0].get("s3", {}).get("object", {}).get("key", "")
        logger.info("S3 event for key=%s — starting KB ingestion", key)

    client = boto3.client("bedrock-agent", region_name=REGION)

    existing = _in_progress_job(client)
    if existing:
        job_id = existing.get("ingestionJobId", "")
        status = existing.get("status", "")
        logger.info("Ingestion already in progress: job=%s status=%s", job_id, status)
        return {"ingestionJobId": job_id, "status": status, "skipped": True}

    token = _client_token(event)
    try:
        resp = client.start_ingestion_job(
            knowledgeBaseId=KB_ID,
            dataSourceId=DS_ID,
            description="Auto-sync app_context.yaml to S3 Vectors",
            clientToken=token,
        )
    except ClientError as exc:
        code = exc.response.get("Error", {}).get("Code", "")
        if code in ("ConflictException", "ServiceQuotaExceededException"):
            existing = _in_progress_job(client)
            if existing:
                job_id = existing.get("ingestionJobId", "")
                status = existing.get("status", "")
                logger.info("Duplicate start swallowed; job=%s status=%s", job_id, status)
                return {"ingestionJobId": job_id, "status": status, "skipped": True}
        raise

    job = resp.get("ingestionJob", {})
    job_id = job.get("ingestionJobId", "")
    status = job.get("status", "")
    logger.info("Ingestion job %s status=%s", job_id, status)
    return {"ingestionJobId": job_id, "status": status}
