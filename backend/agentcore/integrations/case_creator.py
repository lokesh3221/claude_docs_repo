"""Route case creation to mock or external CRM based on CRM_TYPE."""

from __future__ import annotations

import os
from typing import Any, Dict

from integrations.crm.mock import create_mock_case
from integrations.sprinklr_cases import create_external_crm_case
from utils.session_manager import session_manager


def _session_context(session_id: str) -> Dict[str, Any]:
    cust = session_manager.get_customer_info(session_id) or {}
    mobile = cust.get("mobileNo", "")
    full_name = cust.get("customerName", "")
    name_parts = full_name.split()
    return {
        "mobileNo": mobile,
        "customerId": str(cust.get("customerId") or cust.get("profileId") or ""),
        "emailId": cust.get("emailId", ""),
        "first_name": name_parts[0] if name_parts else "",
        "last_name": name_parts[-1] if len(name_parts) > 1 else (name_parts[0] if name_parts else ""),
        "product_model": (cust.get("products") or [{}])[0].get("name", "") if cust.get("products") else "",
    }


def create_support_case(
    session_id: str,
    issue_description: str,
    service_type: str,
    primary_category: str,
) -> Dict[str, Any]:
    crm_type = os.environ.get("CRM_TYPE", "mock").lower()
    if crm_type in ("none", ""):
        return {
            "success": False,
            "error": "CRM integration is disabled for this deployment.",
        }
    if crm_type == "mock":
        return create_mock_case(
            issue_description,
            service_type,
            primary_category,
            _session_context(session_id),
        )
    if crm_type in ("external", "sprinklr"):
        return create_external_crm_case(
            session_id,
            issue_description,
            service_type,
            primary_category,
        )
    return {"success": False, "error": f"Unknown CRM_TYPE: {crm_type}"}
