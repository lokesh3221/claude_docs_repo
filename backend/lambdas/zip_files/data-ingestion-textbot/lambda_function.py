import boto3
import logging
import os

logger = logging.getLogger()
logger.setLevel(logging.INFO)

KNOWLEDGE_BASE_ID = os.environ["KNOWLEDGE_BASE_ID"]
DATA_SOURCE_ID    = os.environ["DATA_SOURCE_ID"]

def lambda_handler(event, context):
    bedrock_agent = boto3.client("bedrock-agent", region_name="ap-south-1")

    for record in event.get("Records", []):
        bucket = record["s3"]["bucket"]["name"]
        key    = record["s3"]["object"]["key"]
        logger.info("File uploaded | bucket=%s | key=%s", bucket, key)

    try:
        response = bedrock_agent.start_ingestion_job(
            knowledgeBaseId=KNOWLEDGE_BASE_ID,
            dataSourceId=DATA_SOURCE_ID,
            description=f"Sync triggered by S3 upload: {key}"
        )

        job = response["ingestionJob"]
        logger.info(
            "Ingestion job started | jobId=%s | status=%s",
            job["ingestionJobId"],
            job["status"]
        )

        return {
            "statusCode": 200,
            "jobId": job["ingestionJobId"],
            "status": job["status"]
        }

    except Exception as e:
        logger.error("Failed to start ingestion job | error=%s", str(e), exc_info=True)
        raise
