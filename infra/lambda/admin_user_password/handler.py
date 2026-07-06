
from __future__ import annotations

import json
import os
import boto3

def handler(event: dict, context) -> dict:
    request_type = event.get("RequestType", "")
    print(f"[admin_user_password] RequestType={request_type}")

    if request_type == "Delete":
        return {"PhysicalResourceId": event.get("PhysicalResourceId", "admin-user-password")}

    admin_email = os.environ["ADMIN_EMAIL"]
    user_pool_id = os.environ["USER_POOL_ID"]
    secret_id = os.environ["SECRET_ID"]

    sm = boto3.client("secretsmanager")
    cognito = boto3.client("cognito-idp")

    secret_response = sm.get_secret_value(SecretId=secret_id)
    raw = secret_response.get("SecretString", "")
    try:
        password = json.loads(raw).get("password", raw)
    except (json.JSONDecodeError, TypeError):
        password = raw

    if not password:
        raise ValueError("Admin password secret is empty")

    cognito.admin_set_user_password(
        UserPoolId=user_pool_id,
        Username=admin_email,
        Password=password,
        Permanent=True,
    )
    print(f"[admin_user_password] Password set for {admin_email}")

    return {"PhysicalResourceId": "admin-user-password"}
