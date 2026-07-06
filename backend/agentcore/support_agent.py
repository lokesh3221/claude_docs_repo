import json
import os
import re
import threading
import time
from typing import Any, Dict, Optional

from strands import Agent
from strands.models import BedrockModel

from agent_tools import classify_ticket, get_order_details, raise_ticket, search_knowledge_base
from integrations.bedrock_kb import kb_search
from integrations.customer_details import (
    build_customer_context_block,
    fetch_customer_details,
)
from integrations.factory import get_enabled_tools
from services.answer_cleanup import clean_answer
from services.query_policy import get_redirect_message, is_internal_tool_mention
from utils.prompt_loader import load_system_prompt
from utils.session_manager import session_manager
from utils.timing import ms_since

MODEL_ID = os.environ["MODEL_ID"]


class SupportChatAgent(Agent):
    def __init__(self):
        t0 = time.perf_counter()
        self._prompt = load_system_prompt()
        print(f"[Agent] Prompt loaded ({len(self._prompt)} chars) in {ms_since(t0)}", flush=True)

        super().__init__(
            tools=get_enabled_tools(),
            model=BedrockModel(model_id=MODEL_ID, temperature=0.1),
            system_prompt=self._prompt,
        )

    def _tool_answer(self, context_msg: str):
        t0 = time.perf_counter()
        if hasattr(self, "messages"):
            self.messages = []
        response = self(context_msg)
        answer = self._extract_text(response)
        answer = re.sub(r"<thinking>.*?</thinking>", "", answer, flags=re.DOTALL).strip()
        print(f"[Handle] TOOL PATH Strands {ms_since(t0)}", flush=True)
        return answer, response

    def handle_query(
        self,
        query: str,
        session_id: str,
        vin: str = "",
        mobile_number: str = "",
        auth_token: str = "",
        context: Optional[Dict[str, str]] = None,
    ) -> Dict[str, Any]:
        t_total = time.perf_counter()
        print(f"\n{'='*60}", flush=True)
        print(f"[Handle] session={session_id} | query={query[:80]}", flush=True)

        try:
            if not query or not query.strip():
                return self._ok("I didn't receive your message. Please try again.", session_id)

            query = " ".join(query.strip().split())
            ctx = context or {}
            reference_id = (
                vin
                or ctx.get("reference_id")
                or ctx.get("account_id")
                or ctx.get("vin")
                or ""
            ).strip()
            mobile_number = (mobile_number or ctx.get("mobile_number") or ctx.get("mobile") or "").strip()
            auth_token = (auth_token or ctx.get("auth_token") or "").strip()
            profile_type = os.environ.get("PROFILE_TYPE", "mock").lower()

            if is_internal_tool_mention(query):
                answer = get_redirect_message()
                self._persist(session_id, query, answer)
                print(f"[Handle] Internal-tool redirect | total {ms_since(t_total)}", flush=True)
                return self._ok(answer, session_id)

            t_s = time.perf_counter()
            session = session_manager.get_session(session_id)
            if not session:
                session_manager.create_session(session_id)
                history = []
            else:
                history = session.get("conversationHistory", [])
            print(f"[Handle] Session {ms_since(t_s)} | {len(history)} msgs", flush=True)

            kb_result: Dict[str, Any] = {}

            def _prefetch_kb():
                nonlocal kb_result
                try:
                    kb_result = kb_search(query)
                except Exception as e:
                    print(f"[Handle] KB pre-fetch error: {e}", flush=True)

            kb_thread = threading.Thread(target=_prefetch_kb, daemon=True)
            kb_thread.start()

            cust_info = session_manager.get_customer_info(session_id)
            is_first_message = len(history) == 0

            if mobile_number and not cust_info:
                if profile_type == "mock" or auth_token:
                    cust_info = fetch_customer_details(mobile_number, auth_token)
                if cust_info:
                    session_manager.set_customer_info(session_id, cust_info)
                    print(f"[Handle] Customer: {cust_info.get('customerName', '?')}", flush=True)

            kb_thread.join()
            if kb_result.get("found"):
                print(f"[Handle] KB pre-fetched {kb_result.get('num_results', 0)} chunks", flush=True)

            def _ctx():
                history_block = ""
                if history:
                    lines = ["[Recent conversation]"]
                    for m in history[-6:]:
                        lines.append(
                            ("User" if m["role"] == "user" else "Assistant")
                            + f": {m['content'][:200]}"
                        )
                    lines.append("[End]\n")
                    history_block = "\n".join(lines) + "\n"
                ctx = f"[Session ID: {session_id}]\n"
                cust_block = build_customer_context_block(cust_info, reference_id, mobile_number)
                if cust_block:
                    ctx += cust_block + "\n\n"
                else:
                    ctx += "\n"
                if is_first_message and cust_info:
                    ctx += "[INSTRUCTION: This is the customer's first message. Greet them by name.]\n\n"
                if history_block:
                    ctx += history_block
                if kb_result.get("found") and kb_result.get("context"):
                    ctx += "[KB Results]\n" + kb_result["context"] + "\n[End KB Results]\n\n"
                ctx += f"User: {query}"
                return ctx

            t_save = time.perf_counter()
            session_manager.add_message(session_id, "user", query)
            print(f"[Handle] User saved {ms_since(t_save)}", flush=True)

            ticket_created = False
            ticket_id = None
            case_number = None
            response_obj = None

            print(
                f"[Handle] → Agent (hybrid, KB_prefetched={kb_result.get('found', False)})",
                flush=True,
            )
            answer, response_obj = self._tool_answer(_ctx())

            answer = clean_answer(answer)

            if response_obj and hasattr(response_obj, "to_dict"):
                state = response_obj.to_dict().get("state", {})
                if isinstance(state, dict):
                    for tc in state.get("tool_calls", []):
                        if tc.get("name") == "raise_ticket":
                            ticket_created = True
                            raw = tc.get("output", "{}")
                            out = json.loads(raw) if isinstance(raw, str) else raw
                            case_number = out.get("case_number") or out.get("ticket_id")
                            ticket_id = str(case_number) if case_number else None
                            break

            session_manager.add_message(session_id, "assistant", answer)
            if ticket_created:
                session_manager.terminate_session(session_id, reason="ticket_created")

            print(
                f"[Handle] TOTAL {ms_since(t_total)} | "
                f"ticket={ticket_created} | len={len(answer)}",
                flush=True,
            )
            print(f"{'='*60}\n", flush=True)

            return {
                "answer": answer,
                "session_id": session_id,
                "ticket_created": ticket_created,
                "ticket_id": ticket_id,
                "case_number": case_number,
                "close_session": ticket_created,
            }

        except Exception as exc:
            print(f"[Handle] ERROR {ms_since(t_total)}: {exc}", flush=True)
            import traceback

            traceback.print_exc()
            return {
                "answer": "Sorry, something went wrong. Please try again.",
                "error": str(exc),
                "session_id": session_id,
                "ticket_created": False,
                "ticket_id": None,
                "case_number": None,
                "close_session": False,
            }

    def _persist(self, session_id: str, query: str, answer: str):
        session = session_manager.get_session(session_id)
        if not session:
            session_manager.create_session(session_id)
        session_manager.add_message(session_id, "user", query)
        session_manager.add_message(session_id, "assistant", answer)

    @staticmethod
    def _ok(answer: str, session_id: str) -> Dict[str, Any]:
        return {
            "answer": answer,
            "session_id": session_id,
            "ticket_created": False,
            "ticket_id": None,
            "case_number": None,
            "close_session": False,
        }

    @staticmethod
    def _extract_text(response: Any) -> str:
        if hasattr(response, "message") and response.message:
            msg = response.message
            if isinstance(msg, dict):
                content = msg.get("content", [])
                if content and isinstance(content, list):
                    return clean_answer(content[0].get("text", str(response)))
            return str(msg)
        if hasattr(response, "text"):
            return response.text
        return str(response)


_agent: Optional[SupportChatAgent] = None


def get_agent() -> SupportChatAgent:
    global _agent
    if _agent is None:
        _agent = SupportChatAgent()
    return _agent


def handle_query(
    query: str,
    session_id: str,
    vin: str = "",
    mobile_number: str = "",
    auth_token: str = "",
    context: Optional[Dict[str, str]] = None,
) -> Dict[str, Any]:
    return get_agent().handle_query(
        query=query,
        session_id=session_id,
        vin=vin,
        mobile_number=mobile_number,
        auth_token=auth_token,
        context=context,
    )
