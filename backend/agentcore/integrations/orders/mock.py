from __future__ import annotations

import re
from typing import Any, Dict, List

from utils.config_loader import load_json_config


def _get_orders() -> List[Dict[str, Any]]:
    data = load_json_config("seed_data/orders.json", "ORDERS_DATA_S3_URI")
    return data.get("orders", [])


def _format_currency(value: float, currency: str = "USD") -> str:
    sym = "₹" if currency == "INR" else "$"
    return f"{sym}{value:,.2f}"


def _detect_intent(msg: str) -> str:
    m = msg.lower().strip()
    if re.search(r"\b(order\s*status|track\s*order|order\s*tracking|status\s*of\s*order)\b", m):
        return "order_status"
    if re.search(r"\b(refund|refunded|refund\s*status|where.*refund|when.*refund)\b", m):
        return "refund"
    if re.search(r"\b(payment\s*method|how\s*did\s*i\s*pay|paid\s*by|payment\s*details)\b", m):
        return "payment"
    if re.search(r"\b(all\s*orders|order\s*history|my\s*orders|completed\s*orders|pending\s*orders)\b", m):
        return "order_history"
    if re.search(r"\b(dealer|who\s*is\s*my\s*dealer|dealer\s*contact|dealer\s*info)\b", m):
        return "dealer"
    if re.search(r"\b(what\s*did\s*i\s*order|order\s*items|product|items\s*in\s*order)\b", m):
        return "items"
    if re.search(r"\b(rating|feedback|review|what\s*rating)\b", m):
        return "rating"
    if re.search(r"\b(discounts?|coupon|promo|offer\s*applied)\b", m):
        return "discount"
    if re.search(r"\b(shipping|delivery\s*address|address)\b", m):
        return "shipping"
    if re.search(r"\b(order\s*#?\s*\d+|order\s*number|order\s*000004591)\b", m):
        return "specific_order"
    if re.search(r"\b(total\s*orders|how\s*many\s*orders|total\s*spent)\b", m):
        return "summary"
    if re.search(r"\b(transaction|order)\b", m):
        return "order_status"
    return "unknown"


class MockOrderProvider:
    def handle_query(self, user_message: str) -> Dict[str, Any]:
        intent = _detect_intent(user_message)
        orders = _get_orders()

        if not orders:
            return {"success": False, "response": "No order data found.", "intent": intent}

        if intent == "order_status":
            by_status: Dict[str, int] = {}
            for o in orders:
                s = o.get("status", "Unknown")
                by_status[s] = by_status.get(s, 0) + 1
            parts = [f"{c} {s}" for s, c in sorted(by_status.items())]
            return {
                "success": True,
                "response": f"You have {len(orders)} orders. " + ", ".join(parts) + ".",
                "intent": intent,
            }

        if intent == "refund":
            for o in orders:
                for pm in o.get("payment_methods", []):
                    if pm.get("refund_amt"):
                        amt = pm.get("refund_amt", "")
                        proc = pm.get("refund_processed_on", pm.get("refund_completion_date", ""))
                        ref = pm.get("refund_bank_ref_no", "")
                        return {
                            "success": True,
                            "response": f"Your refund of ${amt} was processed on {proc}. Bank reference: {ref}",
                            "intent": intent,
                        }
            return {"success": True, "response": "No refund records found for your orders.", "intent": intent}

        if intent == "payment":
            first = orders[0]
            for pm in first.get("payment_methods", []):
                mode = pm.get("payment_mode", pm.get("type", "N/A"))
                return {"success": True, "response": f"You paid via {mode}.", "intent": intent}
            return {"success": True, "response": "Payment details not available for this order.", "intent": intent}

        if intent == "order_history":
            by_status = {}
            total_spent = 0.0
            for o in orders:
                s = o.get("status", "Unknown")
                by_status[s] = by_status.get(s, 0) + 1
                gt = o.get("total", {}).get("grand_total", {})
                total_spent += float(gt.get("value", 0))
            parts = [f"{c} {s}" for s, c in sorted(by_status.items())]
            return {
                "success": True,
                "response": f"You have {len(orders)} orders. " + ", ".join(parts) + f". Total spent: ${total_spent:,.2f}.",
                "intent": intent,
            }

        if intent == "dealer":
            for o in orders:
                d = o.get("dealer")
                if d:
                    return {
                        "success": True,
                        "response": f"Your dealer is {d.get('dealer_name', 'N/A')} in {d.get('city', '')}. Contact: {d.get('phone', 'N/A')}",
                        "intent": intent,
                    }
            return {"success": True, "response": "Dealer information not found for your orders.", "intent": intent}

        if intent == "items":
            for o in orders:
                items = o.get("items", [])
                if items:
                    names = [i.get("product_name", "Item") for i in items]
                    return {
                        "success": True,
                        "response": f"In order #{o.get('order_number', o.get('id', ''))} you ordered: "
                        + ", ".join(names[:5])
                        + ("..." if len(names) > 5 else "."),
                        "intent": intent,
                    }
            return {"success": True, "response": "No item details found for your orders.", "intent": intent}

        if intent == "rating":
            for o in orders:
                r = o.get("rating_details")
                if r:
                    return {
                        "success": True,
                        "response": f"You gave a {r.get('rating', '')}/5 rating. Feedback: {r.get('feedback', '')} — {r.get('feedback_description', '')}",
                        "intent": intent,
                    }
            return {"success": True, "response": "No rating or feedback found for your orders.", "intent": intent}

        if intent == "discount":
            for o in orders:
                discounts = o.get("total", {}).get("discounts", [])
                if discounts:
                    d = discounts[0]
                    return {
                        "success": True,
                        "response": f"Discount applied: {d.get('label', 'N/A')} (code: {d.get('coupon_code', '')})",
                        "intent": intent,
                    }
            return {"success": True, "response": "No discounts were applied to your orders.", "intent": intent}

        if intent == "shipping":
            for o in orders:
                addr = o.get("shipping_address")
                if addr:
                    street = addr.get("street", "")
                    city = addr.get("city", "")
                    return {
                        "success": True,
                        "response": f"Shipping address: {street}, {city} {addr.get('postcode', '')}. Phone: {addr.get('telephone', '')}",
                        "intent": intent,
                    }
            return {"success": True, "response": "Shipping address not found.", "intent": intent}

        if intent == "specific_order":
            num_match = re.search(r"#?\s*(\d{6,})", user_message)
            if num_match:
                onum = num_match.group(1)
                for o in orders:
                    if o.get("order_number") == onum or onum in str(o.get("order_number", "")):
                        gt = o.get("total", {}).get("grand_total", {})
                        return {
                            "success": True,
                            "response": f"Order #{o.get('order_number', onum)} is {o.get('status', 'N/A')}. Total: {_format_currency(gt.get('value', 0), gt.get('currency', 'USD'))}",
                            "intent": intent,
                        }
            o = orders[0]
            gt = o.get("total", {}).get("grand_total", {})
            return {
                "success": True,
                "response": f"Order #{o.get('order_number', o.get('id', ''))} is {o.get('status', 'N/A')}. Total: {_format_currency(gt.get('value', 0), gt.get('currency', 'USD'))}",
                "intent": intent,
            }

        if intent == "summary":
            total_spent = sum(
                float(o.get("total", {}).get("grand_total", {}).get("value", 0))
                for o in orders
            )
            return {
                "success": True,
                "response": f"You have {len(orders)} orders. Total spent: ${total_spent:,.2f}.",
                "intent": intent,
            }

        return {
            "success": True,
            "response": f"You have {len(orders)} orders. I can help with: order status, refund, payment, dealer, items, or shipping. What would you like to know?",
            "intent": intent,
        }
