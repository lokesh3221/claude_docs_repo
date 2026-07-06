import os
import json

import boto3
from botocore.exceptions import ClientError


def get_secret():
    secret_name = os.environ.get("secret_name", "")
    session = boto3.session.Session()
    client = session.client(service_name="secretsmanager")
    try:
        get_secret_value_response = client.get_secret_value(SecretId=secret_name)
    except ClientError as e:
        raise e

    secret = get_secret_value_response["SecretString"]
    secret = json.loads(secret)
    return secret


config_creds = get_secret()

VECTOR_DIM = int(os.environ.get("VECTOR_DIM", 1024))
DB_NAME = os.environ["DB_NAME"]
DB_HOST = os.environ["DB_HOST"]
DB_USER = config_creds.get("username")
DB_PORT = int(os.environ.get("DB_PORT", 5432))
DB_PASS = config_creds.get("password")
TABLE_NAME = os.environ.get("TABLE_NAME", "ticket_knowledge_base")
BEDROCK_MODEL_ID = os.environ.get("BEDROCK_MODEL_ID", "amazon.titan-embed-text-v2:0")
