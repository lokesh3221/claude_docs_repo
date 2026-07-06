import json
import os

import boto3
from botocore.exceptions import ClientError


def _required_env(name: str) -> str:
    value = os.environ.get(name, "").strip()
    if not value:
        raise RuntimeError(f"Missing required environment variable: {name}")
    return value


def get_secret() -> dict:
    secret_name = _required_env("secret_name")
    client = boto3.session.Session().client(service_name="secretsmanager")
    try:
        response = client.get_secret_value(SecretId=secret_name)
    except ClientError:
        raise
    return json.loads(response["SecretString"])


config_creds = get_secret()

VECTOR_DIM = int(os.environ.get("VECTOR_DIM", "1024"))
DB_NAME = _required_env("DB_NAME")
DB_HOST = _required_env("DB_HOST")
DB_PORT = int(os.environ.get("DB_PORT", "5432"))
DB_USER = config_creds["username"]
DB_PASS = config_creds["password"]
TABLE_NAME = _required_env("TABLE_NAME")
BEDROCK_MODEL_ID = _required_env("BEDROCK_MODEL_ID")
CONVERSE_MODEL_ID = _required_env("CONVERSE_MODEL_ID")

