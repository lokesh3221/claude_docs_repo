"""Load guardrails from customer config pack or environment."""

import json
import os
import re
from typing import Any, Dict, List

from utils.config_loader import load_yaml_config


_DEFAULT = {
    "blocked_patterns": [r"\b(sprinkl[er]+|crm\s*tool|case\s*360|adobe\s*(experience|analytics)?)\b"],
    "redirect_message": "I can assist with {{ brand }} app-related queries only. For internal tool support, please contact your IT support team.",
    "redact_terms": ["sprinklr", "crm", "case 360", "adobe"],
    "redact_replacement": "the app",
}


def _guardrails() -> Dict[str, Any]:
    data = load_yaml_config("guardrails.yaml", "GUARDRAILS_S3_URI")
    if not data:
        raw = os.environ.get("GUARDRAILS_JSON", "").strip()
        if raw:
            return json.loads(raw)
    return data or _DEFAULT


def get_redirect_message() -> str:
    cfg = _guardrails()
    brand = os.environ.get("BRAND_NAME", "Support")
    msg = cfg.get("redirect_message", _DEFAULT["redirect_message"])
    return msg.replace("{{ brand }}", brand)


def is_internal_tool_mention(query: str) -> bool:
    cfg = _guardrails()
    patterns = cfg.get("blocked_patterns", _DEFAULT["blocked_patterns"])
    for pattern in patterns:
        if re.search(pattern, query, re.IGNORECASE):
            return True
    return False


def get_redact_terms() -> List[str]:
    return _guardrails().get("redact_terms", _DEFAULT["redact_terms"])


def get_redact_replacement() -> str:
    return _guardrails().get("redact_replacement", _DEFAULT["redact_replacement"])
