"""Jinja2-based prompt template loader."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any, Dict

from jinja2 import Template

from backend.shared.config_loader import load_text_config, _customer_config_dir


def render_prompt(template_name: str, variables: Dict[str, Any]) -> str:
    """Render a prompt template from customers/{id}/prompts/ or S3."""
    env_key = f"PROMPT_{template_name.upper().replace('.', '_')}_URI"
    raw = load_text_config(f"prompts/{template_name}", env_key)
    if not raw:
        local = _customer_config_dir() / "prompts" / template_name
        if local.is_file():
            raw = local.read_text(encoding="utf-8")
    if not raw:
        raise FileNotFoundError(f"Prompt template not found: {template_name}")
    return Template(raw).render(**variables)
