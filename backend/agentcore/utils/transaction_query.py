from typing import Dict


def handle_transaction_query(user_message: str) -> Dict:
    from integrations.factory import get_order_provider

    return get_order_provider().handle_query(user_message)
