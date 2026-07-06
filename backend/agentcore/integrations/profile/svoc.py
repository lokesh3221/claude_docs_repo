from __future__ import annotations

import os
import time
from typing import Any, Dict, List, Optional

import requests

from utils.config_loader import load_json_config
from utils.timing import ms_since

CUSTOMER_DETAILS_API_URL = os.environ.get("CUSTOMER_DETAILS_API_URL", "")
CUSTOMER_DETAILS_API_KEY = os.environ.get("CUSTOMER_DETAILS_API_KEY", "")


def _get_by_path(data: Any, path: str) -> Any:
    current = data
    for part in path.replace("[", ".").replace("]", "").split("."):
        if not part:
            continue
        if isinstance(current, list):
            try:
                current = current[int(part)]
            except (IndexError, ValueError):
                return None
        elif isinstance(current, dict):
            current = current.get(part)
        else:
            return None
    return current


def _render_template(obj: Any, mobile: str) -> Any:
    if isinstance(obj, str):
        return obj.replace("{{mobile}}", mobile)
    if isinstance(obj, dict):
        return {k: _render_template(v, mobile) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_render_template(v, mobile) for v in obj]
    return obj


class SvocProfileProvider:
    def __init__(self) -> None:
        self._mapping = load_json_config(
            "profile/structured_mapping.json",
            "PROFILE_MAPPING_S3_URI",
        )
        if not self._mapping:
            self._mapping = load_json_config(
                "profile/svoc_mapping.json",
                "PROFILE_MAPPING_S3_URI",
            )

    def fetch(self, mobile: str, auth_token: str) -> Optional[Dict[str, Any]]:
        if not mobile:
            return None
        if not CUSTOMER_DETAILS_API_URL:
            print("[Customer] CUSTOMER_DETAILS_API_URL not configured — skipping", flush=True)
            return None
        try:
            template = self._mapping.get("request_template") or {
                "principalMapCode": 1,
                "mobileNo": "{{mobile}}",
            }
            body = _render_template(template, mobile)
            t0 = time.perf_counter()
            resp = requests.post(
                CUSTOMER_DETAILS_API_URL,
                headers={
                    "x-api-key": CUSTOMER_DETAILS_API_KEY,
                    "Authorization": auth_token,
                    "Content-Type": "application/json",
                },
                json=body,
                timeout=10,
            )
            resp.raise_for_status()
            data = resp.json()
            print(f"[Customer] API {ms_since(t0)}", flush=True)

            if data.get("error") is True:
                return None

            paths = self._mapping.get("response_paths", {})
            records = data.get("data") or []
            if not records and not paths:
                return None

            cust = _get_by_path(data, paths.get("customerName", "data[0].customer")) or {}
            if isinstance(cust, str):
                cust = {"customerName": cust}

            asset_details = _get_by_path(data, paths.get("assetDetails", "data[0].assetDetails")) or []
            vehicle_details = _get_by_path(data, paths.get("vehicleDetails", "data[0].vehicleDetails")) or []

            vehicle_fields = self._mapping.get("vehicle_fields", {})
            vehicle_list: List[Dict[str, Any]] = []
            if vehicle_details:
                for v in vehicle_details:
                    vehicle_list.append(
                        {key: v.get(src, "") for key, src in vehicle_fields.items()}
                        if vehicle_fields
                        else {
                            "vinNumber": v.get("vinNumber"),
                            "vinRegistrationNumber": v.get("vinRegistrationNumber"),
                            "vinModelDescription": v.get("vinModelDescription"),
                            "vinVariantDescription": v.get("vinVariantDescription"),
                        }
                    )
            else:
                for a in asset_details:
                    if a.get("assetType") == "VEHICLE" and a.get("assetNum"):
                        vehicle_list.append({
                            "vinNumber": None,
                            "vinRegistrationNumber": a.get("assetNum"),
                            "vinModelDescription": "Vehicle",
                            "vinVariantDescription": f"Reg: {a.get('assetNum')} ({a.get('status', '')})",
                        })

            return {
                "customer": cust if isinstance(cust, dict) else {},
                "assetDetails": asset_details,
                "vehicleDetails": vehicle_details,
                "svocId": _get_by_path(data, paths.get("svocId", "data[0].customer.svocId")),
                "title": _get_by_path(data, paths.get("title", "data[0].customer.title")) or "",
                "customerName": _get_by_path(data, paths.get("customerName", "data[0].customer.customerName")) or "",
                "emailId": _get_by_path(data, paths.get("emailId", "data[0].customer.emailId")) or "",
                "mobileNo": _get_by_path(data, paths.get("mobileNo", "data[0].customer.mobileNo")) or mobile,
                "tier": _get_by_path(data, paths.get("tier", "data[0].customer.tier")),
                "loyaltyPointsBalance": _get_by_path(
                    data, paths.get("loyaltyPointsBalance", "data[0].customer.loyaltyPointsBalance")
                ),
                "vehicles": vehicle_list,
            }
        except Exception as exc:
            print(f"[Customer] API error: {exc}", flush=True)
            return None

    def format_context(self, cust_info: Dict[str, Any]) -> str:
        if not cust_info:
            return ""
        lines: List[str] = []
        cust = cust_info.get("customer") or cust_info
        name = cust.get("customerName") or cust_info.get("customerName", "")
        title = cust.get("title") or cust_info.get("title", "")
        if name:
            lines.append(f"[Customer Name: {title} {name}".strip() + "]")
        tier = cust.get("tier") or cust_info.get("tier")
        if tier:
            lines.append(f"[Customer Tier: {tier}]")
        points = cust.get("loyaltyPointsBalance") or cust_info.get("loyaltyPointsBalance")
        if points is not None:
            lines.append(f"[Loyalty Points: {points}]")
        addr = cust.get("residentialAddressSale") or {}
        if addr and any(addr.values()):
            addr_parts = [
                addr.get("addressLine1"),
                addr.get("cityDesc"),
                addr.get("stateDesc"),
                str(addr.get("pinCode", "")),
            ]
            addr_str = ", ".join(p for p in addr_parts if p)
            if addr_str:
                lines.append(f"[Customer Address: {addr_str}]")
        assets = cust_info.get("assetDetails") or []
        asset_types = self._mapping.get("asset_types") or ["VEHICLE", "INSURANCE", "LOYALTY_CARD"]
        if assets:
            by_type: Dict[str, list] = {}
            for a in assets:
                t = a.get("assetType", "OTHER")
                by_type.setdefault(t, []).append(a)
            asset_lines = []
            for atype in asset_types:
                for a in by_type.get(atype, []):
                    num = a.get("assetNum") or "N/A"
                    status = a.get("status", "")
                    asset_lines.append(f"  - {atype}: {num} ({status})")
            if asset_lines:
                lines.append("[Assets:\n" + "\n".join(asset_lines) + "]")
        vehicles = cust_info.get("vehicleDetails") or cust_info.get("vehicles") or []
        if vehicles:
            v_lines = []
            for v in vehicles[:5]:
                model = v.get("vinModelDescription") or ""
                variant = v.get("vinVariantDescription") or ""
                vin = v.get("vinNumber") or ""
                reg = v.get("vinRegistrationNumber") or ""
                parts = [
                    p
                    for p in [
                        model,
                        variant,
                        f"VIN: {vin}" if vin else "",
                        f"Reg: {reg}" if reg else "",
                    ]
                    if p
                ]
                v_lines.append("  - " + " | ".join(parts))
            if v_lines:
                lines.append("[Vehicle Details:\n" + "\n".join(v_lines) + "]")
        return "\n".join(lines) if lines else ""

    def build_context_block(
        self,
        cust_info: Optional[Dict[str, Any]],
        vin: str,
        mobile: str,
    ) -> str:
        block = self.format_context(cust_info) if cust_info else ""
        if vin and "[Customer VIN:" not in block and "[Vehicle" not in block:
            block += f"\n[Customer VIN: {vin}]" if block else f"[Customer VIN: {vin}]"
        if mobile:
            block += f"\n[Customer Mobile: {mobile}]" if block else f"[Customer Mobile: {mobile}]"
        return block


StructuredProfileProvider = SvocProfileProvider
