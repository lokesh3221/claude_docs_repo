import os
import json
import logging
import psycopg2
from psycopg2 import sql
import boto3
from config import DB_HOST, DB_NAME, DB_USER, DB_PASS, DB_PORT, VECTOR_DIM, TABLE_NAME, BEDROCK_MODEL_ID

def get_logger(name: str = "ticket_ingestion") -> logging.Logger:
    logger = logging.getLogger(name)
    logger.setLevel(logging.INFO)
    if not logger.handlers:
        handler = logging.StreamHandler()
        formatter = logging.Formatter("%(asctime)s | %(levelname)s | %(name)s | %(message)s")
        handler.setFormatter(formatter)
        logger.addHandler(handler)
    return logger

logger = get_logger()

s3_client = boto3.client("s3")


def get_connection():
    """Create PostgreSQL connection using config (Secrets Manager credentials)."""
    conn = psycopg2.connect(
        host=DB_HOST,
        port=DB_PORT,
        user=DB_USER,
        password=DB_PASS,
        database=DB_NAME,
        connect_timeout=10
    )
    cursor = conn.cursor()
    logger.info("DB connection successful")
    return conn, cursor


def generate_embedding(text: str) -> list:
    """Generate embedding using Amazon Titan Embed Text V2 via Bedrock."""
    logger.info("Generating embedding | text_length=%d", len(text))
    try:
        bedrock_runtime = boto3.client("bedrock-runtime", region_name=os.environ.get("AWS_REGION", "ap-south-1"))
        request_body = {
            "inputText": text,
            "dimensions": VECTOR_DIM,
            "normalize": True
        }
        response = bedrock_runtime.invoke_model(
            modelId=BEDROCK_MODEL_ID,
            body=json.dumps(request_body),
            contentType="application/json",
            accept="application/json"
        )
        response_body = json.loads(response["body"].read())
        embedding = response_body.get("embedding")

        if not embedding:
            raise ValueError("No embedding returned from Bedrock")

        logger.info("Embedding generated | dim=%d", len(embedding))
        return embedding

    except Exception as e:
        logger.error("Embedding generation failed | error=%s", str(e), exc_info=True)
        raise

def insert_ticket_metadata(tickets: list, file_name: str) -> dict:
    """Insert ticket metadata with embeddings into the knowledge base table."""
    conn = None
    cursor = None
    successful_inserts = 0
    failed_inserts = 0

    try:
        logger.info("Connecting to database for ingestion...")
        conn, cursor = get_connection()

        logger.info("Starting ticket ingestion | total=%d | file_name=%s", len(tickets), file_name)

        insert_query = sql.SQL("""
            INSERT INTO {} (
                masked_description,
                service_type,
                primary_category,
                file_name,
                embedding
            )
            VALUES (%s, %s, %s, %s, %s::vector)
            RETURNING id;
        """).format(sql.Identifier(TABLE_NAME))

        for idx, ticket in enumerate(tickets, 1):
            try:
                masked_description = ticket.get("masked_description")
                service_type = ticket.get("service_type")
                primary_category = ticket.get("primary_category")

                if not masked_description:
                    raise ValueError("masked_description is missing")

                logger.info("Processing ticket %d/%d | category=%s", idx, len(tickets), primary_category)

                embedding = generate_embedding(masked_description)
                embedding_str = "[" + ",".join(str(x) for x in embedding) + "]"

                cursor.execute(insert_query, (masked_description, service_type, primary_category, file_name, embedding_str))  # nosemgrep: sqlalchemy-execute-raw-query

                record_id = cursor.fetchone()[0]
                conn.commit()

                logger.info("Ticket inserted | id=%s | ticket=%d/%d", record_id, idx, len(tickets))
                successful_inserts += 1

            except Exception as e:
                conn.rollback()
                failed_inserts += 1
                logger.error("Failed to insert ticket | index=%d | error=%s", idx, str(e), exc_info=True)

        logger.info("Ingestion completed | success=%d | failed=%d | total=%d",
                    successful_inserts, failed_inserts, len(tickets))

    except psycopg2.Error:
        logger.critical("Database error during ingestion", exc_info=True)
        raise
    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()
        logger.info("Ingestion DB connection closed")

    return {"successful": successful_inserts, "failed": failed_inserts}


def lambda_handler(event, context):
    """
    Triggered by S3 PUT to Ticket_classification/ prefix.
    Reads the uploaded JSON file, generates embeddings, and inserts into RDS.
    """
    record = event["Records"][0]
    bucket = record["s3"]["bucket"]["name"]
    key = record["s3"]["object"]["key"]

    logger.info("S3 trigger | bucket=%s | key=%s", bucket, key)

    response = s3_client.get_object(Bucket=bucket, Key=key)
    data = json.loads(response["Body"].read().decode("utf-8"))

    if not isinstance(data, list):
        data = [data]

    logger.info("Loaded %d tickets from s3://%s/%s", len(data), bucket, key)

    file_name = key.split("/")[-1]
    result = insert_ticket_metadata(data, file_name)

    return {
        "statusCode": 200,
        "message": f"Ingestion complete. {result['successful']} inserted, {result['failed']} failed from '{key}'."
    }
