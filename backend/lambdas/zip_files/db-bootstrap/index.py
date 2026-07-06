import json
import time

import boto3
import psycopg2

sm = boto3.client("secretsmanager")

MAX_RETRIES = 5
RETRY_DELAY = 10  # seconds


def _get_secret(secret_arn):
    resp = sm.get_secret_value(SecretId=secret_arn)
    return json.loads(resp["SecretString"])


def _connect(secret, host, port, db_name):
    """Connect to a database with retries."""
    last_err = None
    for attempt in range(1, MAX_RETRIES + 1):
        try:
            conn = psycopg2.connect(
                host=host,
                port=int(port),
                user=secret["username"],
                password=secret["password"],
                database=db_name,
                connect_timeout=10,
            )
            return conn
        except psycopg2.OperationalError as exc:
            last_err = exc
            print(f"[attempt {attempt}/{MAX_RETRIES}] connection to {db_name} failed: {exc}")
            if attempt < MAX_RETRIES:
                time.sleep(RETRY_DELAY)
    raise last_err


def _create_ticket_kb(cur):
    """Create ticket_knowledge_base table and index."""
    cur.execute("CREATE EXTENSION IF NOT EXISTS vector;")
    cur.execute("""
        CREATE TABLE IF NOT EXISTS ticket_knowledge_base (
            id BIGSERIAL PRIMARY KEY,
            masked_description TEXT NOT NULL,
            service_type VARCHAR(150),
            primary_category VARCHAR(150),
            file_name VARCHAR(255),
            embedding VECTOR(1024),
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
    """)
    cur.execute("""
        CREATE INDEX IF NOT EXISTS ticket_kb_embedding_index
        ON ticket_knowledge_base
        USING ivfflat (embedding vector_cosine_ops)
        WITH (lists = 100);
    """)


def _run_sql(secret_arn, host, port, db_name, app_db_name):
    secret = _get_secret(secret_arn)

    conn = _connect(secret, host, port, db_name)
    conn.autocommit = True
    cur = conn.cursor()
    cur.execute("CREATE EXTENSION IF NOT EXISTS vector;")
    cur.execute("CREATE SCHEMA IF NOT EXISTS bedrock_integration;")
    cur.execute("""
        CREATE TABLE IF NOT EXISTS bedrock_integration.bedrock_kb (
            id uuid PRIMARY KEY,
            embedding vector(1024),
            chunks text,
            metadata jsonb
        );
    """)
    cur.execute("""
        CREATE INDEX IF NOT EXISTS bedrock_kb_embedding_idx
        ON bedrock_integration.bedrock_kb
        USING hnsw (embedding vector_cosine_ops);
    """)
    cur.execute("""
        CREATE INDEX IF NOT EXISTS bedrock_kb_chunks_fts_idx
        ON bedrock_integration.bedrock_kb
        USING gin (to_tsvector('simple', chunks));
    """)
    _create_ticket_kb(cur)
    cur.close()
    conn.close()

    if app_db_name and app_db_name != db_name:
        print(f"Creating ticket_knowledge_base in app database: {app_db_name}")
        conn = _connect(secret, host, port, app_db_name)
        conn.autocommit = True
        cur = conn.cursor()
        _create_ticket_kb(cur)
        cur.close()
        conn.close()


def handler(event, context):
    request_type = event["RequestType"]
    props = event["ResourceProperties"]
    if request_type in ("Create", "Update"):
        _run_sql(
            props["SecretArn"],
            props["Host"],
            props["Port"],
            props["DatabaseName"],
            props.get("AppDatabaseName", ""),
        )
    return {"PhysicalResourceId": "BedrockKbDbBootstrap"}
