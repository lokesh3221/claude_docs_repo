import os
from typing import Any, Dict

from utils.config_loader import load_json_config


def _load_field_map() -> Dict[str, Any]:
    data = load_json_config("crm/external_crm_field_map.json", "CRM_FIELD_MAP")
    if not data:
        data = load_json_config("crm/sprinklr_field_map.json", "CRM_FIELD_MAP")
    if data:
        return data
    raw = os.environ.get("CRM_FIELD_MAP", "").strip()
    if raw.startswith("{"):
        import json
        return json.loads(raw)
    return {}


def _resolve_binding(binding: str, ctx: Dict[str, Any]) -> str:
    if binding.startswith("env."):
        return os.environ.get(binding[4:], "")
    if binding.startswith("session."):
        return str(ctx.get("session", {}).get(binding[8:], "") or "")
    if binding.startswith("arg."):
        key = binding[4:]
        if key == "issue_description_truncated":
            return str(ctx.get("args", {}).get("issue_description", ""))[:200]
        return str(ctx.get("args", {}).get(key, "") or "")
    return binding


def build_sprinklr_payload(
    issue_description: str,
    service_type: str,
    primary_category: str,
    session_ctx: Dict[str, Any],
) -> Dict[str, Any]:
    cfg = _load_field_map()
    brand = os.environ.get("BRAND_NAME", "Support")
    bind_ctx = {
        "session": session_ctx,
        "args": {
            "issue_description": issue_description,
            "service_type": service_type,
            "primary_category": primary_category,
        },
    }

    custom_properties: Dict[str, list] = dict(cfg.get("static_values", {}))
    for logical_name, field_id in cfg.get("field_map", {}).items():
        binding = cfg.get("dynamic_bindings", {}).get(logical_name)
        if not binding:
            continue
        if binding == "env.BRAND_NAME":
            custom_properties[field_id] = [brand]
        else:
            value = _resolve_binding(binding, bind_ctx)
            custom_properties[field_id] = [value if value else "null"]

    return {
        "subject": primary_category,
        "description": issue_description,
        "firstMessageId": cfg.get("firstMessageId", ""),
        "dueDate": 0,
        "workflow": {
            "customProperties": custom_properties,
            "queues": [],
        },
    }
