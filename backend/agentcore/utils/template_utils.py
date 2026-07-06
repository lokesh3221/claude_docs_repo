"""Simple {{ variable }} template rendering."""

from __future__ import annotations

from typing import Any, Dict


def render_template(text: str, variables: Dict[str, Any]) -> str:
    result = text
    for key, value in variables.items():
        result = result.replace(f"{{{{ {key} }}}}", str(value))
        result = result.replace(f"{{{{{key}}}}}", str(value))
    return result
