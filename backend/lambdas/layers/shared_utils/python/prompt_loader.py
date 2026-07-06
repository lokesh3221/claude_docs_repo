"""Jinja2-based prompt template loader for Lambdas."""

from __future__ import annotations

from typing import Any, Dict

from config_loader import load_text_config, _customer_config_dir
from template_utils import render_template


def render_prompt(template_name: str, variables: Dict[str, Any]) -> str:
    env_key = f"PROMPT_{template_name.upper().replace('.', '_').replace('-', '_')}_URI"
    raw = load_text_config(f"prompts/{template_name}", env_key)
    if not raw:
        local = _customer_config_dir() / "prompts" / template_name
        if local.is_file():
            raw = local.read_text(encoding="utf-8")
    if not raw:
        raise FileNotFoundError(f"Prompt template not found: {template_name}")
    return render_template(raw, variables)
