"""Load ticket classification taxonomy from YAML (local or S3)."""

from __future__ import annotations

from typing import Any, Dict

from config_loader import load_yaml_config


def load_taxonomy() -> Dict[str, Any]:
    data = load_yaml_config("taxonomy.yaml", "TAXONOMY_S3_URI")
    services = data.get("services") if isinstance(data, dict) else None
    if services:
        return services
    defaults = data.get("defaults", {}) if isinstance(data, dict) else {}
    return {
        "General": {
            "description": "General support inquiries",
            "categories": {
                defaults.get("fallback_category", "General Inquiry"): {
                    "description": "Uncategorized support request",
                    "examples": [],
                }
            },
        }
    }


def get_taxonomy_defaults() -> Dict[str, str]:
    data = load_yaml_config("taxonomy.yaml", "TAXONOMY_S3_URI")
    defaults = data.get("defaults", {}) if isinstance(data, dict) else {}
    return {
        "fallback_service": defaults.get("fallback_service", "General"),
        "fallback_category": defaults.get("fallback_category", "General Inquiry"),
    }
