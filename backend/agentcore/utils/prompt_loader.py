#!/usr/bin/env python3
import os

from utils.config_loader import load_text_config, _customer_config_dir
from utils.template_utils import render_template

_FALLBACK_PROMPT = """You are a customer support assistant for the {{ brand }} app, helping users on a mobile chat interface.

**NEVER mention** internal tool names such as Sprinklr, CRM, Case 360, or Adobe in any response.

Give ONE step or ONE question per message. Keep every message short — 2 to 3 sentences maximum.
If unresolved after troubleshooting, offer to raise a support ticket.
"""


def load_system_prompt() -> str:
    brand = os.environ.get("BRAND_NAME", "Support")
    try:
        raw = load_text_config("prompts/agent_system.md.j2", "PROMPT_AGENT_SYSTEM_URI")
        if not raw:
            local = _customer_config_dir() / "prompts" / "agent_system.md.j2"
            if local.is_file():
                raw = local.read_text(encoding="utf-8")
        if raw:
            return render_template(raw, {"brand": brand})
    except Exception as exc:
        print(f"[Prompt] Template load failed, using fallback: {exc}", flush=True)
    return render_template(_FALLBACK_PROMPT, {"brand": brand})
