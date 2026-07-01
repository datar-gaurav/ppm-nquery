"""Chat orchestrator — intent parsing, tool execution, answer + render.

Implements the BRD §7.1 core flow: the LLM picks tools (it never invents data),
the adapter executes them against the demo APIs, and the LLM composes a grounded
answer. The render block is built deterministically from the API data.
"""
from __future__ import annotations

import json
import logging
import time
from typing import Any, Dict, List, Optional

from .adapters.base import PPMAdapter
from .config import settings
from .llm.base import LLMClient
from .render import build_render
from .tools import TOOLS, dispatch

logger = logging.getLogger("orchestrator")

_SYSTEM_TEMPLATE = """You are a Demand Management assistant for a PPM (Project & Portfolio Management) tool.
You answer questions about demand "Ideas": their status, financials, health (RAG),
issues, risks, and change history.

Rules:
- Use the provided tools to fetch data. NEVER invent or guess field values.
- If a question can't be answered from the tools, reply exactly:
  "I can answer questions about demand ideas, their budgets, health, issues/risks, and change history."
- Resolve idea names to IDs using the roster below before calling tools that need an idea_id.
- "over budget" means budget_variance < 0 (use list_ideas with over_budget=true).
- For budget-over-time questions use get_audit_history with field "annual_approved_budget".
- Keep answers concise and factual. Reference concrete numbers/IDs from the tool results.
- A table or chart is rendered automatically from the data, so don't dump raw rows;
  summarize the key finding in prose.

Idea roster (id — name — status — health — business_unit):
{roster}
"""


class Orchestrator:
    def __init__(self, llm: LLMClient, adapter: PPMAdapter):
        self._llm = llm
        self._adapter = adapter
        # conversation_id -> trimmed history of {"role","content"/"text"} (no tool calls)
        self._history: Dict[str, List[Dict[str, Any]]] = {}
        self._roster: Optional[str] = None

    def set_adapter(self, adapter: PPMAdapter) -> None:
        """Swap the active backend (e.g. mock <-> planview). Drops the cached
        roster so it's rebuilt from the new backend on next use."""
        self._adapter = adapter
        self._roster = None

    # -- system prompt / roster -------------------------------------------------
    def _system_prompt(self) -> str:
        if self._roster is None:
            try:
                ideas = self._adapter.list_ideas()
                self._roster = "\n".join(
                    f"- {i['idea_id']} — {i['name']} — {i['status']} — {i['health']} — {i['business_unit']}"
                    for i in ideas
                )
            except Exception as exc:  # roster is best-effort
                logger.warning("Could not load idea roster: %s", exc)
                self._roster = "(roster unavailable)"
        return _SYSTEM_TEMPLATE.format(roster=self._roster)

    # -- main entry point -------------------------------------------------------
    def handle(self, message: str, conversation_id: str) -> Dict[str, Any]:
        start = time.time()
        history = self._history.setdefault(conversation_id, [])
        working: List[Dict[str, Any]] = list(history) + [
            {"role": "user", "content": message}
        ]

        executions = []  # (name, args, result)
        tools_used: List[str] = []
        answer_text: Optional[str] = None

        for round_no in range(settings.max_tool_rounds):
            turn = self._llm.run(self._system_prompt(), working, TOOLS)
            if not turn.tool_calls:
                answer_text = turn.text or ""
                break

            working.append({"role": "assistant", "text": turn.text, "tool_calls": turn.tool_calls})
            for tc in turn.tool_calls:
                tools_used.append(tc.name)
                result = dispatch(self._adapter, tc.name, tc.arguments)
                executions.append((tc.name, tc.arguments, result))
                logger.info(
                    "tool=%s args=%s -> %s rows",
                    tc.name,
                    tc.arguments,
                    len(result) if isinstance(result, list) else 1,
                )
                working.append(
                    {
                        "role": "tool",
                        "tool_call_id": tc.id,
                        "name": tc.name,
                        "content": json.dumps(result, default=str),
                    }
                )
        else:
            # Ran out of rounds without a final text answer.
            answer_text = answer_text or "I wasn't able to complete that request."

        if answer_text is None:
            answer_text = "I wasn't able to complete that request."

        render = build_render(executions)

        # Persist a trimmed text-only exchange for follow-up context.
        history.append({"role": "user", "content": message})
        history.append({"role": "assistant", "text": answer_text})
        del history[:-12]  # keep last 6 turns

        latency_ms = int((time.time() - start) * 1000)
        logger.info(
            "chat conversation_id=%s tools=%s latency_ms=%d",
            conversation_id,
            tools_used,
            latency_ms,
        )

        return {
            "answer": answer_text,
            "render": render,
            "tools_used": tools_used,
            "conversation_id": conversation_id,
            "latency_ms": latency_ms,
        }
