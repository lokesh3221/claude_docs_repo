from __future__ import annotations

from typing import Any, Dict, Optional


class NoopProfileProvider:
    def fetch(self, mobile: str, auth_token: str) -> Optional[Dict[str, Any]]:
        return None

    def format_context(self, cust_info: Dict[str, Any]) -> str:
        return ""

    def build_context_block(
        self,
        cust_info: Optional[Dict[str, Any]],
        reference_id: str,
        mobile: str,
    ) -> str:
        block = ""
        if reference_id:
            block = f"[Reference ID: {reference_id}]"
        if mobile:
            block += f"\n[Customer Mobile: {mobile}]" if block else f"[Customer Mobile: {mobile}]"
        return block
