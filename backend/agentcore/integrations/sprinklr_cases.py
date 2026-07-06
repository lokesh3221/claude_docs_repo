import os
import time
from typing import Any, Dict

import requests

from integrations.crm.sprinklr_payload import build_sprinklr_payload
from integrations.sprinklr_auth import get_sprinklr_tokens
from utils.session_manager import session_manager
from utils.timing import ms_since

CRM_CASE_URL = os.environ.get("CRM_CASE_URL") or os.environ.get("SPRINKLR_CASE_URL", "")


def create_external_crm_case(
    session_id: str,
    issue_description: str,
    service_type: str,
    primary_category: str,
) -> Dict[str, Any]:
    if not CRM_CASE_URL:
        return {
            "success": False,
            "error": "CRM integration is not configured for this deployment.",
        }

    t0 = time.perf_counter()
    try:
        access_token, refresh_token = get_sprinklr_tokens()
        cust = session_manager.get_customer_info(session_id) or {}
        mobile = cust.get("mobileNo", "")
        svoc_id = str(cust.get("svocId", ""))
        email = cust.get("emailId", "")
        full_name = cust.get("customerName", "")
        name_parts = full_name.split()
        first_name = name_parts[0] if name_parts else ""
        last_name = name_parts[-1] if len(name_parts) > 1 else first_name
        vehicle_model = ""
        vehicles = cust.get("vehicles") or []
        if vehicles:
            vehicle_model = vehicles[0].get("vinModelDescription", "")

        session_ctx = {
            "mobileNo": mobile,
            "svocId": svoc_id,
            "emailId": email,
            "first_name": first_name,
            "last_name": last_name,
            "vehicle_model": vehicle_model,
        }

        payload = build_sprinklr_payload(
            issue_description, service_type, primary_category, session_ctx
        )

        headers = {
            "Authorization": f"Bearer {access_token}",
            "Key": refresh_token,
            "accept": "application/json",
            "Content-Type": "application/json",
        }
        if not refresh_token:
            print(
                "[Ticket] WARNING: No refresh_token from OAuth — Key header may be empty",
                flush=True,
            )

        case_resp = requests.post(
            CRM_CASE_URL,
            headers=headers,
            json=payload,
            timeout=30,
        )

        if not case_resp.ok:
            err_body = case_resp.text[:500] if case_resp.text else "(empty)"
            print(f"[Ticket] External CRM {case_resp.status_code} response: {err_body}", flush=True)
        case_resp.raise_for_status()
        case_data = case_resp.json()
        case_number = case_data.get("data", {}).get("caseNumber")
        case_id = case_data.get("data", {}).get("id", "")

        print(f"[Ticket] Created case #{case_number} (id={case_id}) in {ms_since(t0)}", flush=True)
        return {
            "success": True,
            "ticket_id": str(case_number),
            "case_number": case_number,
            "case_id": case_id,
            "service_type": service_type,
            "primary_category": primary_category,
        }

    except Exception as exc:
        print(f"[Ticket] Error: {exc}", flush=True)
        return {"success": False, "error": str(exc)}
