"""Integration factory — selects CRM, profile, and tool adapters from runtime config."""

from __future__ import annotations

import json
import os
from typing import Any, Callable, Dict, List, Optional

from integrations.orders.mock import MockOrderProvider
from integrations.orders.noop import NoopOrderProvider
from integrations.profile.mock import MockProfileProvider
from integrations.profile.noop import NoopProfileProvider
from integrations.profile.rest import RestProfileProvider
from integrations.profile.svoc import StructuredProfileProvider

_profile_provider = None
_order_provider = None


def _crm_type() -> str:
    return os.environ.get("CRM_TYPE", "mock").lower()


def _profile_type() -> str:
    return os.environ.get("PROFILE_TYPE", "mock").lower()


def get_feature_flags() -> Dict[str, Any]:
    raw = os.environ.get("FEATURE_FLAGS", "").strip()
    if raw:
        try:
            return json.loads(raw)
        except json.JSONDecodeError:
            pass
    crm = _crm_type()
    return {
        "tools": {
            "search_knowledge_base": True,
            "classify_ticket": True,
            "raise_ticket": crm not in ("none", ""),
            "get_order_details": os.environ.get("ORDER_PROVIDER", "mock") != "none",
        },
        "integrations": {
            "crm": crm,
            "profile": _profile_type(),
            "orders": os.environ.get("ORDER_PROVIDER", "mock"),
        },
    }


def get_profile_provider():
    global _profile_provider
    if _profile_provider is not None:
        return _profile_provider
    profile_type = _profile_type()
    if profile_type == "mock":
        _profile_provider = MockProfileProvider()
    elif profile_type == "rest":
        _profile_provider = RestProfileProvider()
    elif profile_type in ("structured", "svoc"):
        _profile_provider = StructuredProfileProvider()
    else:
        _profile_provider = NoopProfileProvider()
    return _profile_provider


def get_order_provider():
    global _order_provider
    if _order_provider is not None:
        return _order_provider
    provider = os.environ.get("ORDER_PROVIDER", "mock").lower()
    if provider == "mock":
        _order_provider = MockOrderProvider()
    else:
        _order_provider = NoopOrderProvider()
    return _order_provider


def fetch_customer_details(mobile: str, auth_token: str) -> Optional[Dict[str, Any]]:
    return get_profile_provider().fetch(mobile, auth_token)


def build_customer_context_block(
    cust_info: Optional[Dict[str, Any]],
    reference_id: str,
    mobile: str,
) -> str:
    return get_profile_provider().build_context_block(cust_info, reference_id, mobile)


def get_enabled_tools() -> List[Callable]:
    from agent_tools import classify_ticket, get_order_details, raise_ticket, search_knowledge_base

    flags = get_feature_flags().get("tools", {})
    brand = os.environ.get("BRAND_NAME", "Support")
    tools: List[Callable] = []
    if flags.get("search_knowledge_base", True):
        search_knowledge_base.__doc__ = f"Search the {brand} knowledge base (features, how-to, troubleshooting)."
        tools.append(search_knowledge_base)
    if flags.get("get_order_details", False):
        tools.append(get_order_details)
    if flags.get("classify_ticket", True):
        tools.append(classify_ticket)
    if flags.get("raise_ticket", False):
        tools.append(raise_ticket)
    return tools
