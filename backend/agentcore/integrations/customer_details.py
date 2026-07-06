"""Backward-compatible re-exports — profile logic lives in integrations.profile + factory."""

from integrations.factory import (
    build_customer_context_block,
    fetch_customer_details,
)

__all__ = ["fetch_customer_details", "build_customer_context_block"]
