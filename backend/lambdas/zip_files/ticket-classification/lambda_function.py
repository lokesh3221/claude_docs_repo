
import os
import json
import time
from config import CONVERSE_MODEL_ID
from database import search_ticket_knowledge_base
from Logger import logger
import boto3
from taxonomy_loader import load_taxonomy

KNOWLEDGE_BASE = load_taxonomy()

def _closest_key(query: str, keys: list[str]) -> str | None:
    """Return the best matching key using case-insensitive substring/prefix logic."""
    query_lower = query.lower().strip()
    # 1. Exact match (case-insensitive)
    for k in keys:
        if k.lower() == query_lower:
            return k
    # 2. Starts-with match
    for k in keys:
        if k.lower().startswith(query_lower) or query_lower.startswith(k.lower()):
            return k
    # 3. Substring match
    for k in keys:
        if query_lower in k.lower() or k.lower() in query_lower:
            return k
    return None


def lookup_category_details(items: list[str]) -> dict:
    """
    Tool implementation.

    Accepts a list of strings — each entry is either:
      - A service name alone:              "Driver on-Demand"
      - A service + category pair:         "Driver on-Demand", "Financial & Incident Issues"
        (passed as two consecutive entries, or as "Service | Category")

    Returns a dict with resolved data or error messages per query.
    """
    result = {}

    # Normalise: support both ["Svc", "Cat"] pairs and "Svc | Cat" strings
    resolved_queries = []  # list of (service_query, category_query | None)
    i = 0
    while i < len(items):
        item = items[i].strip()
        if "|" in item:
            parts = [p.strip() for p in item.split("|", 1)]
            resolved_queries.append((parts[0], parts[1]))
            i += 1
        else:
            # Peek at next: if it looks like a category (not a known service), pair them
            service_names = list(KNOWLEDGE_BASE.keys())
            next_is_service = False
            if i + 1 < len(items):
                next_item = items[i + 1].strip()
                next_is_service = bool(_closest_key(next_item, service_names))

            if i + 1 < len(items) and not next_is_service:
                resolved_queries.append((item, items[i + 1].strip()))
                i += 2
            else:
                resolved_queries.append((item, None))
                i += 1

    for (svc_query, cat_query) in resolved_queries:
        service_names = list(KNOWLEDGE_BASE.keys())
        matched_svc = _closest_key(svc_query, service_names)

        if not matched_svc:
            result[svc_query] = {"error": f"Service '{svc_query}' not found"}
            continue

        svc_data = KNOWLEDGE_BASE[matched_svc]

        if cat_query is None:
            # Return everything for this service
            result[matched_svc] = {
                "service": matched_svc,
                "description": svc_data["description"],
                "categories": svc_data["categories"]
            }
        else:
            cat_names = list(svc_data["categories"].keys())
            matched_cat = _closest_key(cat_query, cat_names)

            if not matched_cat:
                result[f"{matched_svc} > {cat_query}"] = {
                    "error": f"Category '{cat_query}' not found under service '{matched_svc}'",
                    "available_categories": cat_names
                }
            else:
                cat_data = svc_data["categories"][matched_cat]
                result[f"{matched_svc} > {matched_cat}"] = {
                    "service": matched_svc,
                    "category": matched_cat,
                    "description": cat_data["description"],
                    "examples": cat_data["examples"]
                }

    return result


TOOL_CONFIG = {
    "tools": [
        {
            "toolSpec": {
                "name": "lookup_category_details",
                "description": (
                    "Look up detailed descriptions and examples for one or more "
                    "service types and/or categories. "
                    "Pass a list of strings. Each string can be a service name alone "
                    "(returns all categories for that service) or a 'Service | Category' "
                    "pair (returns just that category's description and examples). "
                    "You can also pass alternating service and category names as separate "
                    "list entries. Use this tool when you need more detail before finalising "
                    "your classification."
                ),
                "inputSchema": {
                    "json": {
                        "type": "object",
                        "properties": {
                            "items": {
                                "type": "array",
                                "items": {"type": "string"},
                                "description": (
                                    "List of service/category identifiers. Examples: "
                                    '["Driver on-Demand"] — all categories for this service; '
                                    '["Driver on-Demand", "Financial & Incident Issues"] — specific category; '
                                    '["Driver on-Demand | Financial & Incident Issues"] — pipe-separated pair.'
                                )
                            }
                        },
                        "required": ["items"]
                    }
                }
            }
        }
    ]
}


def get_system_prompt(user_description: str, similar_tickets: str) -> str:
    service_summary_lines = []
    for svc_name, svc_data in KNOWLEDGE_BASE.items():
        category_names = ", ".join(svc_data["categories"].keys())
        service_summary_lines.append(
            f"- **{svc_name}**: {svc_data['description']}\n"
            f"  Categories: {category_names}"
        )
    service_summary = "\n".join(service_summary_lines)

    _brand = os.environ.get("BRAND_NAME", "Support")
    try:
        from prompt_loader import render_prompt
        return render_prompt(
            "classification_system.md.j2",
            {
                "brand": _brand,
                "service_summary": service_summary,
                "user_description": user_description,
                "similar_tickets": similar_tickets if similar_tickets else "None available.",
            },
        )
    except Exception as exc:
        logger.warning(f"Template prompt failed, using inline fallback: {exc}")

    return f"""# {_brand} Ticket Classification System

## YOUR TASK
You are an expert ticket classification assistant for {_brand}'s customer support platform.
Analyse the customer issue and classify it into the correct **service_type** and **primary_category**.

## AVAILABLE SERVICES (with category names)
{service_summary}

## HOW TO CLASSIFY
1. Read the customer description carefully.
2. Review the similar historical tickets for patterns.
3. If you are unsure about a service or category, call the `lookup_category_details` tool
   with the service/category names you want to inspect — it will return full descriptions
   and examples to help you decide.
4. Once confident, return your final classification.

## CUSTOMER DESCRIPTION
<customer_description>
{user_description}
</customer_description>

## SIMILAR HISTORICAL TICKETS
<similar_tickets>
{similar_tickets if similar_tickets else "None available."}
</similar_tickets>

## OUTPUT FORMAT
Return ONLY a valid JSON object — no extra text, no markdown fences:
{{"masked_description": "2 or 3 line summary of the complete user issue",
  "service_type": "selected service type",
  "primary_category": "selected primary category",
  "reason_chosen":"brief reason for this category and service type selection"}}
"""

def build_user_message(user_description: str, similar_tickets: str) -> str:
    return (
        "Classify the customer issue described above. "
        "Use the lookup_category_details tool if you need more detail on any service or category. "
        "Return only the JSON object when done."
    )

def classify_with_llm(user_description: str, similar_tickets: str) -> dict:
    """
    Agentic loop:
      1. Send system prompt + user message to the model with tools available.
      2. If the model calls `lookup_category_details`, execute it and feed the
         result back as a tool_result message.
      3. Repeat until the model returns a plain text response (the JSON classification).
    """
    bedrock = boto3.client("bedrock-runtime")

    messages = [
        {
            "role": "user",
            "content": [{"text": build_user_message(user_description, similar_tickets)}]
        }
    ]

    system = [{"text": get_system_prompt(user_description, similar_tickets)}]
    logger.info(f"Starting agentic loop for classification... with system prompt {system}")
    max_iterations = 10  # safety cap

    for iteration in range(max_iterations):
        logger.info("Bedrock Converse call | model=%s | iteration=%d", CONVERSE_MODEL_ID, iteration + 1)

        response = bedrock.converse(
            modelId=CONVERSE_MODEL_ID,
            system=system,
            messages=messages,
            toolConfig=TOOL_CONFIG,
            inferenceConfig={
                "maxTokens": 1024,
                "temperature": 0.1
            }
        )

        stop_reason = response.get("stopReason", "")
        response_content = response["output"]["message"]["content"]

        logger.info("Stop reason: %s", stop_reason)

        # Append assistant turn to history
        messages.append({"role": "assistant", "content": response_content})

        if stop_reason == "tool_use":
            tool_results = []

            for block in response_content:
                if block.get("type") != "toolUse" and "toolUse" not in block:
                    continue

                tool_block = block.get("toolUse") or block
                tool_name = tool_block.get("name") or block.get("name")
                tool_use_id = tool_block.get("toolUseId") or block.get("toolUseId")
                tool_input = tool_block.get("input") or block.get("input", {})

                logger.info("Tool called: %s | input=%s", tool_name, json.dumps(tool_input))

                if tool_name == "lookup_category_details":
                    items = tool_input.get("items", [])
                    tool_output = lookup_category_details(items)
                else:
                    tool_output = {"error": f"Unknown tool: {tool_name}"}

                logger.info("Tool result: %s", json.dumps(tool_output))

                tool_results.append({
                    "toolResult": {
                        "toolUseId": tool_use_id,
                        "content": [{"text": json.dumps(tool_output, indent=2)}]
                    }
                })

            # Feed tool results back to the model
            messages.append({"role": "user", "content": tool_results})
            continue  # next iteration

        raw_text = ""
        for block in response_content:
            if "text" in block:
                raw_text = block["text"].strip()
                break

        logger.info("LLM final response: %s", raw_text)

        # Strip markdown fences if present
        if "```" in raw_text:
            raw_text = raw_text.split("```")[1]
            if raw_text.lower().startswith("json"):
                raw_text = raw_text[4:]
            raw_text = raw_text.strip()

        # Extract JSON object even if the model adds text before/after it
        start = raw_text.find("{")
        end = raw_text.rfind("}") + 1
        if start == -1 or end == 0:
            raise ValueError(f"No JSON object found in LLM response: {raw_text}")
        raw_text = raw_text[start:end]

        result = json.loads(raw_text)
        return result

    raise RuntimeError("Max iterations reached without a final classification response.")


def _response(status_code: int, body: dict) -> dict:
    return {
        "statusCode": status_code,
        "headers": {
            "Content-Type": "application/json",
            "Access-Control-Allow-Origin": "*",
            "Access-Control-Allow-Methods": "POST, OPTIONS",
            "Access-Control-Allow-Headers": "Content-Type, X-Amz-Date, Authorization, X-Api-Key, X-Amz-Security-Token"
        },
        "body": json.dumps(body)
    }

def lambda_handler(event, context):
    """
    Pipeline:
      description → embedding → vector search → LLM classification (with tool use) → JSON response
    """
    if event.get("httpMethod") == "OPTIONS":
        return _response(200, {})

    try:
        # 1. Parse input
        body = event.get("body", "{}")
        if isinstance(body, str):
            body = json.loads(body)

        user_desc = body.get("description", "").strip()
        if not user_desc:
            return _response(400, {"error": "Missing or empty 'description' field"})

        logger.info("Received description | length=%d", len(user_desc))

        similar_tickets = search_ticket_knowledge_base(user_desc)
        logger.info("Similar tickets retrieved:\n%s", similar_tickets)

        # 3. LLM classification with agentic tool-use loop
        classification = classify_with_llm(user_desc, similar_tickets)
        classification["search_results"] = similar_tickets

        logger.info("Classification result: %s", json.dumps(classification))
        return _response(200, classification)

    except json.JSONDecodeError as e:
        logger.error("JSON parse error: %s", str(e))
        return _response(400, {"error": f"Invalid JSON: {str(e)}"})
    except Exception:
        logger.error("Unhandled error in lambda_handler", exc_info=True)
        return _response(500, {"error": "Internal server error"})

