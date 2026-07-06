from __future__ import annotations

import copy
import json
import os
import queue
import threading
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterator, Optional

from strands import Agent
from strands.agent.conversation_manager import SummarizingConversationManager
from strands.models import BedrockModel

from eval.pricing import calculate_cost
from subagents import InvestigationContext, subagent_handlers
from subagents import context as investigation

from .tools import diagnose

MODEL_ID = os.environ.get("MODEL_ID", "apac.anthropic.claude-sonnet-4-20250514-v1:0")
SESSION_BUDGET_USD = float(os.environ.get("RCA_SESSION_BUDGET_USD", "5.00"))
METRICS_LOG_PATH = os.environ.get("RCA_METRICS_LOG_PATH", "").strip() or None
SUMMARY_RATIO = float(os.environ.get("RCA_SUMMARY_RATIO", "0.3"))
PRESERVE_RECENT_MESSAGES = int(os.environ.get("RCA_PRESERVE_RECENT_MESSAGES", "10"))

_STREAM_ITEM_TIMEOUT_SEC = int(
    os.environ.get("RCA_AGENT_STREAM_IDLE_TIMEOUT_SECONDS", "600")
)

_PROMPT_PATH = Path(__file__).resolve().parent / "prompt.txt"

def _load_system_prompt() -> str:
    if _PROMPT_PATH.is_file():
        return _PROMPT_PATH.read_text(encoding="utf-8").strip()
    return (
        "You are an RCA supervisor. Call diagnose first to narrow suspects, "
        "then analyze_service_metadata, then analyze_cloudwatch only if metadata "
        "was not conclusive."
    )

SYSTEM_PROMPT = _load_system_prompt()

_history_lock = threading.Lock()
_session_messages: dict[str, list] = {}

_metrics_lock = threading.Lock()
_session_metrics: dict[str, dict] = {}

def _empty_session_record(session_id: str) -> dict:
    return {
        "session_id": session_id,
        "turn_count": 0,
        "input_tokens": 0,
        "output_tokens": 0,
        "total_tokens": 0,
        "latency_seconds": 0.0,
        "llm_cost_usd": 0.0,
        "aws_api_cost_usd": 0.0,
        "total_cost_usd": 0.0,
        "tools_called": [],
        "turns": [],
    }

def _update_session_metrics(session_id: str, turn: dict) -> dict:
    with _metrics_lock:
        s = _session_metrics.setdefault(session_id, _empty_session_record(session_id))
        s["turn_count"] += 1
        s["input_tokens"] += int(turn.get("input_tokens", 0))
        s["output_tokens"] += int(turn.get("output_tokens", 0))
        s["total_tokens"] += int(turn.get("total_tokens", 0))
        s["latency_seconds"] = round(s["latency_seconds"] + float(turn.get("latency_seconds", 0.0)), 2)
        s["llm_cost_usd"] = round(s["llm_cost_usd"] + float(turn.get("llm_cost_usd", 0.0)), 6)
        s["aws_api_cost_usd"] = round(s["aws_api_cost_usd"] + float(turn.get("aws_api_cost_usd", 0.0)), 6)
        s["total_cost_usd"] = round(s["llm_cost_usd"] + s["aws_api_cost_usd"], 6)
        for t in turn.get("tools_called", []):
            if t not in s["tools_called"]:
                s["tools_called"].append(t)
        s["turns"].append(turn)
        return copy.deepcopy(s)

def get_session_metrics(session_id: str) -> Optional[dict]:
    with _metrics_lock:
        record = _session_metrics.get(session_id)
        if record is None:
            return None
        return copy.deepcopy(record)

def _append_metrics_jsonl(turn: dict) -> None:
    if not METRICS_LOG_PATH:
        return
    try:
        with open(METRICS_LOG_PATH, "a", encoding="utf-8") as f:
            f.write(json.dumps(turn) + "\n")
    except Exception as exc:
        print(f"[Session] metrics-log write failed: {exc}", flush=True)

def _msg_role(m: dict) -> str:
    r = m.get("role", "")
    return str(r.value) if hasattr(r, "value") else str(r)

def _extra_instructions_for_history(messages: list | None) -> str:
    if not messages:
        return ""
    n_user = sum(1 for m in messages if _msg_role(m) == "user")
    n_asst = sum(1 for m in messages if _msg_role(m) == "assistant")
    return (
        "\n\n[SESSION CONTEXT — apply strictly]\n"
        f"- This thread already has {n_user} user message(s) and {n_asst} assistant message(s).\n"
        "- Do NOT repeat any question you already asked above.\n"
        "- Honor any answers the user has already provided; advance the investigation.\n"
        "- If the user adds concrete symptoms, call diagnose() with those terms;\n"
        "  do not restart generic triage questions you already asked.\n"
    )

def _full_system_prompt(messages: list | None) -> str:
    return SYSTEM_PROMPT + _extra_instructions_for_history(messages)

def _ms_since(t0: float) -> str:
    return f"{(time.perf_counter() - t0) * 1000:.0f}ms"

def _make_callback(q: "queue.Queue[dict | None]"):
    def _callback(**kwargs: Any) -> None:
        data: str = kwargs.get("data", "")
        complete: bool = kwargs.get("complete", False)
        event: dict = kwargs.get("event", {})

        tool_use = event.get("contentBlockStart", {}).get("start", {}).get("toolUse")
        if tool_use:
            name = tool_use.get("name", "")
            print(f"\n[Tool] {name}", flush=True)
            q.put({"type": "tool-use", "tool": name})

        if data:
            q.put({"type": "text-delta", "text": data})

        if complete and data:
            print("[Stream] text block complete", flush=True)

    return _callback

def _make_emitter(q: "queue.Queue[dict | None]"):
    def _emit(event: dict) -> None:
        try:
            q.put(event)
        except Exception:
            pass

    return _emit

def _extract_metrics(agent_result: Any) -> tuple[dict, float, list[str]]:
    try:
        m = getattr(agent_result, "metrics", None)
        if m is None:
            return {}, 0.0, []
        usage = dict(getattr(m, "accumulated_usage", {}) or {})
        cycles = list(getattr(m, "cycle_durations", []) or [])
        tools = list((getattr(m, "tool_metrics", {}) or {}).keys())
        return usage, float(sum(cycles)), tools
    except Exception:
        return {}, 0.0, []

class SupervisorAgent:
    def __init__(self) -> None:
        t0 = time.perf_counter()
        self._model_id = MODEL_ID
        print(f"[Agent] Initialized in {_ms_since(t0)}", flush=True)

    def _build_agent(self, callback, messages: list | None) -> Agent:
        hist = copy.deepcopy(messages) if messages else []
        guardrail_id = os.environ.get("GUARDRAIL_ID", "").strip()
        guardrail_version = os.environ.get("GUARDRAIL_VERSION", "DRAFT")
        return Agent(
            tools=[diagnose, *subagent_handlers()],
            model=BedrockModel(
                model_id=self._model_id,
                temperature=0.1,
                guardrail_config={
                    "guardrailIdentifier": guardrail_id,
                    "guardrailVersion": guardrail_version,
                } if guardrail_id else None,
            ),
            system_prompt=_full_system_prompt(hist),
            callback_handler=callback,
            messages=hist,
            conversation_manager=SummarizingConversationManager(
                summary_ratio=SUMMARY_RATIO,
                preserve_recent_messages=PRESERVE_RECENT_MESSAGES,
            ),
        )

    def stream_query(
        self,
        query: str,
        session_id: str,
        cancel_event: threading.Event | None = None,
    ) -> Iterator[dict]:
        print(f"\n{'='*60}", flush=True)
        print(f"[Stream] session={session_id} | query_len={len(query)}", flush=True)
        t0 = time.perf_counter()

        with _history_lock:
            hist = copy.deepcopy(_session_messages.get(session_id, []))

        q: "queue.Queue[dict | None]" = queue.Queue()
        error_holder: list = []

        ctx = InvestigationContext(
            session_id=session_id,
            budget_usd=SESSION_BUDGET_USD,
            emit=_make_emitter(q),
        )

        def run() -> None:
            try:
                if cancel_event and cancel_event.is_set():
                    return
                with investigation.use(ctx):
                    agent = self._build_agent(_make_callback(q), hist)
                    if cancel_event and cancel_event.is_set():
                        return
                    result = agent(query)
                if cancel_event and cancel_event.is_set():
                    return
                with _history_lock:
                    _session_messages[session_id] = copy.deepcopy(agent.messages)

                usage, latency, tools = _extract_metrics(result)
                input_tokens = int(usage.get("inputTokens", 0) or 0)
                output_tokens = int(usage.get("outputTokens", 0) or 0)
                total_tokens = int(usage.get("totalTokens", 0) or 0)
                llm_cost = calculate_cost(MODEL_ID, input_tokens, output_tokens)
                aws_cost = float(ctx.spent_usd or 0.0)
                total_cost = round(llm_cost + aws_cost, 6)

                turn_metrics = {
                    "session_id": session_id,
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                    "input_tokens": input_tokens,
                    "output_tokens": output_tokens,
                    "total_tokens": total_tokens,
                    "latency_seconds": round(latency, 2),
                    "tools_called": tools,
                    "llm_cost_usd": llm_cost,
                    "aws_api_cost_usd": aws_cost,
                    "total_cost_usd": total_cost,
                }
                session_snap = _update_session_metrics(session_id, turn_metrics)
                _append_metrics_jsonl(turn_metrics)

                print(
                    f"[Stream] tokens=in:{input_tokens} out:{output_tokens} "
                    f"total:{total_tokens} | latency={latency:.2f}s | "
                    f"llm_cost=${llm_cost:.4f} | tools={tools}",
                    flush=True,
                )
                print(
                    f"[Session] session={session_id} | turn={session_snap['turn_count']} "
                    f"| total_tokens={session_snap['total_tokens']} "
                    f"| llm_cost=${session_snap['llm_cost_usd']:.4f} "
                    f"| aws_cost=${session_snap['aws_api_cost_usd']:.4f} "
                    f"| total=${session_snap['total_cost_usd']:.4f} "
                    f"| latency={session_snap['latency_seconds']:.2f}s",
                    flush=True,
                )

                q.put(
                    {
                        "type": "investigation-summary",
                        "session_id": session_id,
                        "spent_usd": aws_cost,
                        "budget_usd": ctx.budget_usd,
                        "findings": ctx.findings,
                        "calls": ctx.calls,
                        "input_tokens": input_tokens,
                        "output_tokens": output_tokens,
                        "total_tokens": total_tokens,
                        "latency_seconds": round(latency, 2),
                        "tools_called": tools,
                        "llm_cost_usd": llm_cost,
                        "total_cost_usd": total_cost,
                        "session_metrics": {
                            "turn_count": session_snap["turn_count"],
                            "total_tokens": session_snap["total_tokens"],
                            "input_tokens": session_snap["input_tokens"],
                            "output_tokens": session_snap["output_tokens"],
                            "llm_cost_usd": session_snap["llm_cost_usd"],
                            "aws_api_cost_usd": session_snap["aws_api_cost_usd"],
                            "total_cost_usd": session_snap["total_cost_usd"],
                            "latency_seconds": session_snap["latency_seconds"],
                            "tools_called": session_snap["tools_called"],
                        },
                    }
                )
            except Exception as exc:
                error_holder.append(exc)
                import traceback
                traceback.print_exc()
            finally:
                q.put(None)

        thread = threading.Thread(target=run, daemon=True)
        thread.start()

        while True:
            if cancel_event and cancel_event.is_set():
                print(f"[Stream] cancelled session={session_id}", flush=True)
                break
            try:
                item = q.get(timeout=_STREAM_ITEM_TIMEOUT_SEC)
            except queue.Empty:
                if cancel_event and cancel_event.is_set():
                    break
                raise TimeoutError(
                    f"Agent response timed out after {_STREAM_ITEM_TIMEOUT_SEC} s "
                    "(no SSE activity — set RCA_AGENT_STREAM_IDLE_TIMEOUT_SECONDS to adjust)"
                ) from None
            if item is None:
                break
            yield item

        if cancel_event and cancel_event.is_set():
            print(f"[Stream] TOTAL {_ms_since(t0)} (cancelled)", flush=True)
            print(f"{'='*60}\n", flush=True)
            return

        if error_holder:
            raise error_holder[0]

        print(f"[Stream] TOTAL {_ms_since(t0)}", flush=True)
        print(f"{'='*60}\n", flush=True)

    def handle_query(self, query: str, session_id: str) -> Dict[str, Any]:
        t_total = time.perf_counter()
        try:
            text_parts: list[str] = []
            metrics: dict = {}
            for ev in self.stream_query(query, session_id):
                ev_type = ev.get("type")
                if ev_type == "text-delta" and ev.get("text"):
                    text_parts.append(ev["text"])
                elif ev_type == "investigation-summary":
                    metrics = {
                        "input_tokens": ev.get("input_tokens", 0),
                        "output_tokens": ev.get("output_tokens", 0),
                        "total_tokens": ev.get("total_tokens", 0),
                        "latency_seconds": ev.get("latency_seconds", 0),
                        "tools_called": ev.get("tools_called", []),
                        "aws_api_cost": ev.get("spent_usd", 0.0),
                        "llm_cost_usd": ev.get("llm_cost_usd", 0.0),
                        "total_cost_usd": ev.get("total_cost_usd", 0.0),
                        "session_metrics": ev.get("session_metrics", {}),
                    }
            answer = "".join(text_parts) or "No response generated."
            print(f"[Handle] TOTAL {_ms_since(t_total)} | len={len(answer)}", flush=True)
            return {"answer": answer, "session_id": session_id, "metrics": metrics}
        except Exception as exc:
            print(f"[Handle] ERROR {_ms_since(t_total)}: {exc}", flush=True)
            return {
                "answer": "Sorry, something went wrong during diagnosis. Please try again.",
                "error": str(exc),
                "session_id": session_id,
            }

_agent: Optional[SupervisorAgent] = None

def get_agent() -> SupervisorAgent:
    global _agent
    if _agent is None:
        _agent = SupervisorAgent()
    return _agent

def stream_query(
    query: str,
    session_id: str,
    cancel_event: threading.Event | None = None,
) -> Iterator[dict]:
    return get_agent().stream_query(
        query=query, session_id=session_id, cancel_event=cancel_event
    )

def handle_query(query: str, session_id: str) -> Dict[str, Any]:
    return get_agent().handle_query(query=query, session_id=session_id)
