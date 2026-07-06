import os
from typing import Optional

import jwt
from jwt import PyJWKClient

REGION = os.environ["AWS_REGION"]
USER_POOL_ID = os.environ["COGNITO_USER_POOL_ID"]
CLIENT_ID = os.environ["COGNITO_CLIENT_ID"]

JWKS_URL = (
    f"https://cognito-idp.{REGION}.amazonaws.com/{USER_POOL_ID}/.well-known/jwks.json"
)

_jwks_client: Optional[PyJWKClient] = None


def _get_jwks_client() -> PyJWKClient:
    global _jwks_client
    if _jwks_client is None:
        _jwks_client = PyJWKClient(JWKS_URL)
    return _jwks_client


def validate_cognito_token(token: str) -> bool:
    if not token or not token.strip():
        return False
    token = token.strip()
    issuer = f"https://cognito-idp.{REGION}.amazonaws.com/{USER_POOL_ID}"
    try:
        jwks_client = _get_jwks_client()
        signing_key = jwks_client.get_signing_key_from_jwt(token)
        payload = jwt.decode(
            token,
            signing_key.key,
            algorithms=["RS256"],
            audience=CLIENT_ID,
            issuer=issuer,
            options={"verify_exp": True},
        )
        return payload.get("token_use") == "id"
    except jwt.ExpiredSignatureError:
        print(f"[CognitoAuth] Token expired (pool={USER_POOL_ID[:20]}..., client={CLIENT_ID[:12]}...)")
        return False
    except jwt.InvalidAudienceError as e:
        print(f"[CognitoAuth] Invalid audience: {e} (expected aud={CLIENT_ID})")
        return False
    except jwt.InvalidIssuerError as e:
        print(f"[CognitoAuth] Invalid issuer: {e} (expected {issuer})")
        return False
    except Exception as e:
        print(f"[CognitoAuth] JWT verification failed: {type(e).__name__}: {e}")
        return False
