from Logger import logger
import json
import time

import boto3
import psycopg2
from psycopg2 import sql

from config import VECTOR_DIM, DB_NAME, DB_HOST, DB_USER, DB_PORT, DB_PASS, TABLE_NAME, BEDROCK_MODEL_ID, CONVERSE_MODEL_ID


def get_connection(retries: int = 5, sleep_seconds: int = 5):
    """Create and return a (conn, cursor) pair with retry logic."""
    last_exception = None
    for attempt in range(1, retries + 1):
        try:
            logger.info("DB connect attempt %d/%d", attempt, retries)
            conn = psycopg2.connect(
                host=DB_HOST,
                port=DB_PORT,
                user=DB_USER,
                password=DB_PASS,
                database=DB_NAME,
                connect_timeout=10,
            )
            conn.autocommit = True
            cursor = conn.cursor()
            logger.info("DB connection successful")
            return conn, cursor
        except psycopg2.OperationalError as e:
            last_exception = e
            logger.warning("DB connection failed | attempt=%d | error=%s", attempt, str(e))
            if attempt < retries:
                logger.info("Retrying in %d seconds...", sleep_seconds)
                time.sleep(sleep_seconds)
    logger.critical("All DB connection attempts failed")
    raise last_exception


def generate_embedding(text: str) -> list:
    """Generate a 1024-dim embedding via Amazon Titan Embed V2."""
    logger.info("Generating embedding | text_length=%d", len(text))
    bedrock = boto3.client("bedrock-runtime")
    body = json.dumps({
        "inputText": text,
        "dimensions": VECTOR_DIM,
        "normalize": True
    })
    response = bedrock.invoke_model(
        modelId=BEDROCK_MODEL_ID,
        body=body,
        contentType="application/json",
        accept="application/json"
    )
    data = json.loads(response["body"].read())
    embedding = data.get("embedding")
    if not embedding:
        raise ValueError("No embedding returned from Bedrock")
    logger.info("Embedding generated | dim=%d", len(embedding))
    return embedding

def search_ticket_knowledge_base(
    query_text: str,
    top_k: int = 8,
    similarity_threshold: float = 0.2   # tuned for your ticket data
) -> str:
    """
    Search ticket_knowledge_base using semantic vector similarity.

    Returns:
        Formatted string:
        1|service_type|primary_category|masked_description
        2|service_type|primary_category|masked_description
    """
    conn = None
    cursor = None
    try:
        logger.info("Connecting to database for search...")
        conn, cursor = get_connection()
        logger.info("Database connection established")

        logger.info("Generating embedding for query via Bedrock...")
        query_embedding = generate_embedding(query_text)
        logger.info("Generated query embedding | dim=%d", len(query_embedding))

        embedding_str = "[" + ",".join(str(x) for x in query_embedding) + "]"

        raw_query = sql.SQL("""
            WITH scored AS (
                SELECT
                    service_type,
                    primary_category,
                    masked_description,
                    1 - (embedding <=> %s::vector) AS similarity_score
                FROM {}
            )
            SELECT
                ROW_NUMBER() OVER (ORDER BY similarity_score DESC) AS sl_no,
                service_type,
                primary_category,
                masked_description,
                similarity_score
            FROM scored
            WHERE similarity_score >= %s
            ORDER BY similarity_score DESC
            LIMIT %s;
        """).format(sql.Identifier(TABLE_NAME))

        cursor.execute(raw_query, (embedding_str, similarity_threshold, top_k))  # nosemgrep: sqlalchemy-execute-raw-query

        rows = cursor.fetchall()

        logger.info(
            "Search completed | results_found=%d | threshold=%.2f",
            len(rows), similarity_threshold
        )

        if not rows:
            logger.info("No matching tickets found for query")
            return ""

        formatted_results = "\n".join(
            f"{int(row[0])}|{row[1]}|{row[2]}|{row[3]}"
            for row in rows
        )

        logger.info("Search results:\n%s", formatted_results)
        return formatted_results

    except psycopg2.Error:
        logger.critical("Database error during search", exc_info=True)
        return ""
    except Exception:
        logger.critical("Unexpected error during search", exc_info=True)
        return ""
    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()
        logger.info("Search DB connection closed")
