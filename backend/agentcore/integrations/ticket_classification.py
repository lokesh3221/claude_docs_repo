import os
import time
from typing import Any, Dict

import requests

from utils.timing import ms_since

TICKET_CLASSIFICATION_API_URL = os.environ["TICKET_CLASSIFICATION_API_URL"]
TICKET_CLASSIFICATION_API_KEY = os.environ["TICKET_CLASSIFICATION_API_KEY"]


def classify_support_ticket(description: str) -> Dict[str, Any]:
    t0 = time.perf_counter()
    try:
        resp = requests.post(
            TICKET_CLASSIFICATION_API_URL,
            headers={"Content-Type": "application/json", "x-api-key": TICKET_CLASSIFICATION_API_KEY},
            json={"description": description},
            timeout=30,
        )
        resp.raise_for_status()
        result = resp.json()
        print(f"[Classify] {ms_since(t0)}", flush=True)
        return {
            "success": True,
            "masked_description": result.get("masked_description", description),
            "service_type": result.get("service_type", "General"),
            "primary_category": result.get("primary_category", "General Inquiry"),
            "reason_chosen": result.get("reason_chosen", description),
        }
    except Exception as exc:
        return {"success": False, "error": str(exc)}
