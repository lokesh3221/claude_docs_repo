from __future__ import annotations

from typing import Any, Dict


class NoopOrderProvider:
    def handle_query(self, user_message: str) -> Dict[str, Any]:
        return {
            "success": False,
            "response": "Order lookup is not configured for this deployment.",
            "intent": "disabled",
        }
