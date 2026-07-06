from __future__ import annotations

from typing import Any, Dict


def create_noop_case(**kwargs) -> Dict[str, Any]:
    return {
        "success": False,
        "error": "CRM integration is not configured for this deployment.",
    }
