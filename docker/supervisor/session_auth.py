from __future__ import annotations

import base64
import json
import os
import re
import time
import uuid

_SESSION_ID_RE = re.compile(r"^[a-zA-Z0-9_-]{1,64}$")
_MAX_STORAGE_KEY_LEN = 256
_CLOCK_SKEW_LEEWAY_SECONDS = 60

def _expected_issuer() -> str:
    return os.environ.get("RCA_JWT_ISSUER", "").strip()

def _allowed_clients() -> set[str]:
    raw = os.environ.get("RCA_JWT_ALLOWED_CLIENTS", "")
    return {c.strip() for c in raw.split(",") if c.strip()}

def _decode_jwt_payload(segment: str) -> dict | None:
    try:
        padding = "=" * (-len(segment) % 4)
        data = json.loads(base64.urlsafe_b64decode(segment + padding))
        return data if isinstance(data, dict) else None
    except (json.JSONDecodeError, ValueError, UnicodeDecodeError):
        return None

def _audience_candidates(claims: dict) -> set[str]:
    candidates: set[str] = set()
    for key in ("client_id", "aud"):
        value = claims.get(key)
        if isinstance(value, list):
            candidates.update(str(v) for v in value)
        elif value:
            candidates.add(str(value))
    return candidates

def _claims_valid(claims: dict) -> bool:
    now = time.time()
    exp = claims.get("exp")
    expected_iss = _expected_issuer()

    if expected_iss:

        if not isinstance(exp, (int, float)) or now > exp + _CLOCK_SKEW_LEEWAY_SECONDS:
            return False
        nbf = claims.get("nbf")
        if isinstance(nbf, (int, float)) and now + _CLOCK_SKEW_LEEWAY_SECONDS < nbf:
            return False
        if claims.get("iss") != expected_iss:
            return False
        allowed = _allowed_clients()
        if allowed and not (_audience_candidates(claims) & allowed):
            return False
        return True

    if isinstance(exp, (int, float)) and now > exp + _CLOCK_SKEW_LEEWAY_SECONDS:
        return False
    return True

def jwt_sub_from_authorization(auth_header: str | None) -> str | None:
    if not auth_header or not auth_header.lower().startswith("bearer "):
        return None
    token = auth_header.split(" ", 1)[1].strip()
    parts = token.split(".")
    if len(parts) != 3:
        return None
    claims = _decode_jwt_payload(parts[1])
    if claims is None or not _claims_valid(claims):
        return None
    sub = claims.get("sub")
    return str(sub).strip() if sub else None

def resolve_storage_session_id(
    user_sub: str | None,
    client_session_id: str | None,
    *,
    require_user: bool = False,
) -> str:
    if require_user and not user_sub:
        raise ValueError("Authentication required")
    raw = (client_session_id or "").strip() or str(uuid.uuid4())
    if not _SESSION_ID_RE.match(raw):
        raise ValueError("session_id must be 1–64 alphanumeric characters, hyphens, or underscores")
    if user_sub:
        key = f"{user_sub}#{raw}"
    else:
        key = raw
    if len(key) > _MAX_STORAGE_KEY_LEN:
        raise ValueError("session_id too long")
    return key
