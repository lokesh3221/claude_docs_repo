"""Integration adapter protocols."""

from __future__ import annotations

from typing import Any, Dict, Optional, Protocol


class CaseCreator(Protocol):
    def create_case(
        self,
        session_id: str,
        issue_description: str,
        service_type: str,
        primary_category: str,
    ) -> Dict[str, Any]: ...


class CustomerProfileProvider(Protocol):
    def fetch(self, mobile: str, auth_token: str) -> Optional[Dict[str, Any]]: ...

    def format_context(self, cust_info: Dict[str, Any]) -> str: ...

    def build_context_block(
        self,
        cust_info: Optional[Dict[str, Any]],
        vin: str,
        mobile: str,
    ) -> str: ...


class OrderQueryProvider(Protocol):
    def handle_query(self, user_message: str) -> Dict[str, Any]: ...
