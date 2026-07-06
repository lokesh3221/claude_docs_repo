"""Mock CRM — simulates case creation for demos without a live CRM API.

Replace by setting CRM_TYPE=external and providing CRM_* credentials at deploy time.
"""

from __future__ import annotations

import time
import uuid
from typing import Any, Dict

from utils.timing import ms_since


def create_mock_case(
    issue_description: str,
    service_type: str,
    primary_category: str,
    session_ctx: Dict[str, Any] | None = None,
) -> Dict[str, Any]:
    t0 = time.perf_counter()
    session_ctx = session_ctx or {}
    case_number = f"DEMO-{uuid.uuid4().hex[:8].upper()}"
    print(
        f"[Ticket] Mock case #{case_number} | service={service_type} | "
        f"category={primary_category} | {ms_since(t0)}",
        flush=True,
    )
    return {
        "success": True,
        "ticket_id": case_number,
        "case_number": case_number,
        "case_id": str(uuid.uuid4()),
        "service_type": service_type,
        "primary_category": primary_category,
        "mock": True,
        "summary": issue_description[:200],
        "contact": {
            "mobile": session_ctx.get("mobileNo", ""),
            "email": session_ctx.get("emailId", ""),
            "customer_id": session_ctx.get("customerId", ""),
        },
    }
