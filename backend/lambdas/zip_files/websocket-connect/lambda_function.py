import json
import os
import boto3
from datetime import datetime, timedelta
from typing import Dict, Any

TABLE_NAME = os.environ.get("DYNAMODB_TABLE_NAME")

dynamodb = boto3.resource("dynamodb")


def lambda_handler(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    """Handle new WebSocket connections.

    JWT validation is handled by the API Gateway Lambda REQUEST authorizer.
    This handler only stores the connection in DynamoDB.
    """
    connection_id = event["requestContext"]["connectionId"]
    query_params = event.get("queryStringParameters") or {}

    if not TABLE_NAME:
        print(f"[Connect] Accepted {connection_id} (TABLE_NAME not set, skipping DynamoDB)")
        return {
            "statusCode": 200,
            "body": json.dumps({"message": "Connected"}),
        }

    try:
        user_id = query_params.get("user_id")
        ttl = int((datetime.utcnow() + timedelta(hours=2)).timestamp())
        dynamodb.Table(TABLE_NAME).put_item(
            Item={
                "connectionId": connection_id,
                "userId": user_id or "anonymous",
                "connectedAt": datetime.utcnow().isoformat(),
                "ttl": ttl,
            }
        )
        print(f"[Connect] Stored connection: {connection_id}, user: {user_id or 'anonymous'}")
        return {
            "statusCode": 200,
            "body": json.dumps({"message": "Connected"}),
        }
    except Exception as e:
        print(f"[Connect] DynamoDB error: {str(e)}")
        return {
            "statusCode": 500,
            "body": json.dumps({"message": "Failed to connect", "error": str(e)}),
        }
