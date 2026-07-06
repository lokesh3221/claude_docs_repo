from __future__ import annotations

import json
import re
from typing import Iterator, Optional

_FENCE_RE = re.compile(
    r"```(?:[a-z]+)?\s*\n?(.+?)\n?```",
    re.DOTALL | re.IGNORECASE,
)

def _balanced_objects(text: str) -> Iterator[str]:
    depth = 0
    start = -1
    in_string = False
    escape = False
    for i, c in enumerate(text):
        if escape:
            escape = False
            continue
        if c == "\\":
            escape = True
            continue
        if c == '"':
            in_string = not in_string
            continue
        if in_string:
            continue
        if c == "{":
            if depth == 0:
                start = i
            depth += 1
        elif c == "}":
            if depth > 0:
                depth -= 1
                if depth == 0 and start >= 0:
                    yield text[start : i + 1]
                    start = -1

def parse_final_json(text: str, fallback_extras: Optional[dict] = None) -> dict:
    s = text.strip()

    try:
        parsed = json.loads(s)
        if isinstance(parsed, dict):
            return parsed
    except json.JSONDecodeError:
        pass

    for m in _FENCE_RE.finditer(s):
        body = m.group(1).strip()

        if body.lower().startswith("json"):
            body = body[4:].lstrip()
        try:
            parsed = json.loads(body)
            if isinstance(parsed, dict):
                return parsed
        except json.JSONDecodeError:
            continue

    for cand in sorted(_balanced_objects(s), key=len, reverse=True):
        try:
            parsed = json.loads(cand)
            if isinstance(parsed, dict):
                return parsed
        except json.JSONDecodeError:
            continue

    out: dict = {"summary": text[:500]}
    if fallback_extras:
        out.update(fallback_extras)
    return out
