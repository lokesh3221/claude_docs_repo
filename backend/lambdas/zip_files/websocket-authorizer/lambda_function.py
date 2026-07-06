"""Shared Lambda REQUEST authorizer for WebSocket $connect and REST Ticket Classification API.

Validates Cognito ID tokens (RS256) from the query string parameter ``token``.
Returns an IAM Allow/Deny policy and passes the raw token in ``context.token``
so downstream Lambdas can use it without re-validating.
"""

import os

import jwt
from jwt import PyJWKClient

REGION = os.environ["AWS_REGION"]
USER_POOL_ID = os.environ["COGNITO_USER_POOL_ID"]
CLIENT_ID = os.environ["COGNITO_CLIENT_ID"]

ISSUER = f"https://cognito-idp.{REGION}.amazonaws.com/{USER_POOL_ID}"
JWKS_CLIENT = PyJWKClient(f"{ISSUER}/.well-known/jwks.json")

DENY = {
    "principalId": "unauthorized",
    "policyDocument": {
        "Version": "2012-10-17",
        "Statement": [{"Action": "execute-api:Invoke", "Effect": "Deny", "Resource": "*"}],
    },
}


def lambda_handler(event, context):
    method_arn = event.get("methodArn") or event.get("routeArn") or "*"
    query_params = event.get("queryStringParameters") or {}
    token = (query_params.get("token") or "").strip()

    if not token:
        print("[Authorizer] No token in query string")
        return DENY

    try:
        signing_key = JWKS_CLIENT.get_signing_key_from_jwt(token)
        payload = jwt.decode(
            token,
            signing_key.key,
            algorithms=["RS256"],
            audience=CLIENT_ID,
            issuer=ISSUER,
            options={"verify_exp": True},
        )

        if payload.get("token_use") != "id":
            print(f"[Authorizer] Wrong token_use: {payload.get('token_use')}")
            return DENY

        principal_id = payload.get("sub", "user")
        print(f"[Authorizer] Authorized: {principal_id}")

        return {
            "principalId": principal_id,
            "policyDocument": {
                "Version": "2012-10-17",
                "Statement": [{"Action": "execute-api:Invoke", "Effect": "Allow", "Resource": method_arn}],
            },
            "context": {"token": token},
        }

    except jwt.ExpiredSignatureError:
        print("[Authorizer] Token expired")
    except jwt.InvalidAudienceError as e:
        print(f"[Authorizer] Invalid audience: {e}")
    except jwt.InvalidIssuerError as e:
        print(f"[Authorizer] Invalid issuer: {e}")
    except Exception as e:
        print(f"[Authorizer] JWT verification failed: {type(e).__name__}: {e}")

    return DENY
