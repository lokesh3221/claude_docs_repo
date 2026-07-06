"""Load ticket classification taxonomy from YAML (local or S3)."""

from __future__ import annotations

import os
from typing import Any, Dict

from backend.shared.config_loader import load_yaml_config


def load_taxonomy() -> Dict[str, Any]:
    """Return service → {description, categories} mapping."""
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
        "fallback_service": defaults.get("fallback_service", os.environ.get("FALLBACK_SERVICE", "General")),
        "fallback_category": defaults.get("fallback_category", os.environ.get("FALLBACK_CATEGORY", "General Inquiry")),
    }
