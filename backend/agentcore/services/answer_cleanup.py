import re

from services.guardrails_config import get_redact_replacement, get_redact_terms


_STRIP_PREFIXES = re.compile(
    r"^("
    r"(According to (our|the) (knowledge base|KB|documentation)[,.]?\s*)"
    r"|(Based on (our|the) (knowledge base|KB|documentation)[,.]?\s*)"
    r"|(Here'?s? what I found[:.]\s*)"
    r"|(Here'?s? the information[:.]\s*)"
    r"|(From (our|the) (knowledge base|KB)[,.]?\s*)"
    r"|(The knowledge base (says|states|indicates)[:.]\s*)"
    r"|(I found the following information[:.]\s*)"
    r"|(Here are the details[:.]\s*)"
    r"|(Here'?s? how[:.]\s*)"
    r")+",
    re.IGNORECASE,
)
_STRIP_TOOLS = re.compile(
    r"\b(" + "|".join(re.escape(t) for t in [
        "Sprinklr", "CRM tool", "Case 360", "Adobe Experience", "Adobe"
    ]) + r")\b",
    re.IGNORECASE,
)
_STRIP_TOOL_XML = re.compile(
    r"<function_calls>.*?</function_calls>\s*"
    r"(<function_results>.*?</function_results>)?\s*"
    r"|<invoke>.*?</invoke>\s*"
    r"|\[Checking your account\.\.\.\]\s*"
    r"|\[Retrieving.*?\]\s*",
    re.DOTALL | re.IGNORECASE,
)


def clean_answer(text: str) -> str:
    text = text.strip()
    text = _STRIP_TOOL_XML.sub("", text).strip()
    text = _STRIP_PREFIXES.sub("", text).strip()
    replacement = get_redact_replacement()
    for term in get_redact_terms():
        text = re.sub(re.escape(term), replacement, text, flags=re.IGNORECASE)
    text = _STRIP_TOOLS.sub(replacement, text)
    if text:
        text = text[0].upper() + text[1:]
    return text
