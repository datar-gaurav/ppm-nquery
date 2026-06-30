"""OpenAI implementation of the LLM client (provider-configurable alternative).

Uses the OpenAI Chat Completions API with function/tool calling. Selected when
LLM_PROVIDER=openai.
"""
from __future__ import annotations

import json
from typing import Any, Dict, List

from openai import OpenAI

from .base import LLMClient, LLMTurn, ToolCall


class OpenAIClient(LLMClient):
    def __init__(self, api_key: str | None, model: str):
        self._client = OpenAI(api_key=api_key) if api_key else OpenAI()
        self._model = model

    @property
    def model(self) -> str:
        return self._model

    @staticmethod
    def _to_openai_tools(tools: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        return [
            {
                "type": "function",
                "function": {
                    "name": t["name"],
                    "description": t["description"],
                    "parameters": t["parameters"],
                },
            }
            for t in tools
        ]

    @staticmethod
    def _to_openai_messages(system: str, messages: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        out: List[Dict[str, Any]] = [{"role": "system", "content": system}]
        for m in messages:
            role = m["role"]
            if role == "user":
                out.append({"role": "user", "content": m["content"]})
            elif role == "assistant":
                msg: Dict[str, Any] = {"role": "assistant", "content": m.get("text") or None}
                if m.get("tool_calls"):
                    msg["tool_calls"] = [
                        {
                            "id": tc.id,
                            "type": "function",
                            "function": {"name": tc.name, "arguments": json.dumps(tc.arguments)},
                        }
                        for tc in m["tool_calls"]
                    ]
                out.append(msg)
            elif role == "tool":
                out.append(
                    {
                        "role": "tool",
                        "tool_call_id": m["tool_call_id"],
                        "content": m["content"],
                    }
                )
        return out

    def run(
        self,
        system: str,
        messages: List[Dict[str, Any]],
        tools: List[Dict[str, Any]],
    ) -> LLMTurn:
        resp = self._client.chat.completions.create(
            model=self._model,
            messages=self._to_openai_messages(system, messages),
            tools=self._to_openai_tools(tools),
        )
        choice = resp.choices[0].message
        tool_calls: List[ToolCall] = []
        for tc in choice.tool_calls or []:
            args = json.loads(tc.function.arguments or "{}")
            tool_calls.append(ToolCall(id=tc.id, name=tc.function.name, arguments=args))
        return LLMTurn(text=choice.content, tool_calls=tool_calls)
