"""Mock profile provider — returns demo customer data from the config pack seed file.

Replace by setting PROFILE_TYPE=rest (or structured) and PROFILE_API_* credentials at deploy.
"""

from __future__ import annotations

from typing import Any, Dict, Optional

from utils.config_loader import load_json_config


def _load_profiles() -> Dict[str, Any]:
    data = load_json_config("seed_data/profiles.json", "PROFILES_DATA_S3_URI")
    return {
        "profiles": data.get("profiles") or {},
        "default": data.get("default") or {},
    }


class MockProfileProvider:
    """Lookup profile by mobile/account key from seed_data/profiles.json."""

    def fetch(self, mobile: str, auth_token: str) -> Optional[Dict[str, Any]]:
        if not mobile:
            return None
        store = _load_profiles()
        key = mobile.strip()
        profile = store["profiles"].get(key) or store["default"]
        if not profile:
            return None
        result = dict(profile)
        result.setdefault("mobileNo", key)
        return result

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
        account = cust_info.get("accountId") or cust_info.get("account_id", "")
        if account:
            lines.append(f"[Account ID: {account}]")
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
            block += (
                f"\n[Reference ID: {reference_id}]"
                if block
                else f"[Reference ID: {reference_id}]"
            )
        return block
