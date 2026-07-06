from __future__ import annotations

import os
import time
from typing import Any, Dict, Optional

import requests

from utils.config_loader import load_json_config
from utils.timing import ms_since

CUSTOMER_DETAILS_API_URL = os.environ.get("CUSTOMER_DETAILS_API_URL", "")
CUSTOMER_DETAILS_API_KEY = os.environ.get("CUSTOMER_DETAILS_API_KEY", "")


def _render_template(obj: Any, mobile: str) -> Any:
    if isinstance(obj, str):
        return obj.replace("{{mobile}}", mobile)
    if isinstance(obj, dict):
        return {k: _render_template(v, mobile) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_render_template(v, mobile) for v in obj]
    return obj


class RestProfileProvider:
    """Generic REST profile adapter driven by profile/rest_mapping.json."""

    def __init__(self) -> None:
        self._mapping = load_json_config(
            "profile/rest_mapping.json",
            "PROFILE_MAPPING_S3_URI",
        )

    def fetch(self, mobile: str, auth_token: str) -> Optional[Dict[str, Any]]:
        if not mobile or not CUSTOMER_DETAILS_API_URL:
            return None
        template = self._mapping.get("request_template") or {"mobile": "{{mobile}}"}
        body = _render_template(template, mobile)
        method = (self._mapping.get("method") or "POST").upper()
        headers = {"Content-Type": "application/json"}
        if CUSTOMER_DETAILS_API_KEY:
            headers["x-api-key"] = CUSTOMER_DETAILS_API_KEY
        if auth_token:
            headers["Authorization"] = auth_token
        try:
            t0 = time.perf_counter()
            if method == "GET":
                resp = requests.get(CUSTOMER_DETAILS_API_URL, headers=headers, timeout=10)
            else:
                resp = requests.post(
                    CUSTOMER_DETAILS_API_URL, headers=headers, json=body, timeout=10
                )
            resp.raise_for_status()
            data = resp.json()
            print(f"[Customer] REST API {ms_since(t0)}", flush=True)
            display = self._mapping.get("display_fields") or ["name", "email"]
            result: Dict[str, Any] = {"customer": data, "mobileNo": mobile}
            for field in display:
                if field in data:
                    result[field] = data[field]
            if "name" in data:
                result["customerName"] = data["name"]
            if "email" in data:
                result["emailId"] = data["email"]
            return result
        except Exception as exc:
            print(f"[Customer] REST API error: {exc}", flush=True)
            return None

    def format_context(self, cust_info: Dict[str, Any]) -> str:
        if not cust_info:
            return ""
        lines = []
        name = cust_info.get("customerName") or cust_info.get("name", "")
        if name:
            lines.append(f"[Customer Name: {name}]")
        email = cust_info.get("emailId") or cust_info.get("email", "")
        if email:
            lines.append(f"[Customer Email: {email}]")
        return "\n".join(lines)

    def build_context_block(
        self,
        cust_info: Optional[Dict[str, Any]],
        reference_id: str,
        mobile: str,
    ) -> str:
        block = self.format_context(cust_info) if cust_info else ""
        if mobile:
            block += f"\n[Customer Mobile: {mobile}]" if block else f"[Customer Mobile: {mobile}]"
        if reference_id:
            block += f"\n[Reference ID: {reference_id}]" if block else f"[Reference ID: {reference_id}]"
        return block
