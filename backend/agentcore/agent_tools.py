from typing import Dict

from strands import tool

from integrations.bedrock_kb import kb_search
from integrations.case_creator import create_support_case
from integrations.ticket_classification import classify_support_ticket
from utils.transaction_query import handle_transaction_query


@tool
def search_knowledge_base(query: str) -> Dict:
    """Search the customer app knowledge base (features, how-to, troubleshooting)."""
    return kb_search(query)


@tool
def get_order_details(user_query: str) -> Dict:
    """Order/transaction status, refunds, payments, dealer, items."""
    result = handle_transaction_query(user_query)
    return {
        "success": result.get("success", False),
        "response": result.get("response", ""),
        "intent": result.get("intent", "unknown"),
    }


@tool
def classify_ticket(description: str) -> Dict:
    """Classify a support ticket after user confirms."""
    return classify_support_ticket(description)


@tool
def raise_ticket(
    session_id: str,
    issue_description: str,
    service_type: str,
    primary_category: str,
) -> Dict:
    """Create a support ticket; use classify_ticket first for categories."""
    return create_support_case(
        session_id=session_id,
        issue_description=issue_description,
        service_type=service_type,
        primary_category=primary_category,
    )
