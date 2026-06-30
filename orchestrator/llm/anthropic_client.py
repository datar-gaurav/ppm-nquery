"""Anthropic (Claude) implementation of the LLM client.

Uses the official Anthropic SDK with native tool calling. Default model is
claude-opus-4-8. Effort is kept low — intent parsing and short answer
formatting are simple, and the chatbot targets sub-3s responses.
"""
from __future__ import annotations

import json
from typing import Any, Dict, List

import anthropic

from .base import LLMClient, LLMTurn, ToolCall


class AnthropicClient(LLMClient):
    def __init__(self, api_key: str | None, model: str):
        self._client = anthropic.Anthropic(api_key=api_key) if api_key else anthropic.Anthropic()
        self._model = model

    @property
    def model(self) -> str:
        return self._model

    @staticmethod
    def _to_anthropic_tools(tools: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        return [
            {
                "name": t["name"],
                "description": t["description"],
                "input_schema": t["parameters"],
            }
            for t in tools
        ]

    @staticmethod
    def _to_anthropic_messages(messages: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        out: List[Dict[str, Any]] = []
        for m in messages:
            role = m["role"]
            if role == "user":
                out.append({"role": "user", "content": m["content"]})
            elif role == "assistant":
                content: List[Dict[str, Any]] = []
                if m.get("text"):
                    content.append({"type": "text", "text": m["text"]})
                for tc in m.get("tool_calls", []):
                    content.append(
                        {
                            "type": "tool_use",
                            "id": tc.id,
                            "name": tc.name,
                            "input": tc.arguments,
                        }
                    )
                out.append({"role": "assistant", "content": content})
            elif role == "tool":
                block = {
                    "type": "tool_result",
                    "tool_use_id": m["tool_call_id"],
                    "content": m["content"],
                }
                # Merge consecutive tool results into one user message.
                if out and out[-1]["role"] == "user" and isinstance(out[-1]["content"], list):
                    out[-1]["content"].append(block)
                else:
                    out.append({"role": "user", "content": [block]})
        return out

    def run(
        self,
        system: str,
        messages: List[Dict[str, Any]],
        tools: List[Dict[str, Any]],
    ) -> LLMTurn:
        resp = self._client.messages.create(
            model=self._model,
            max_tokens=2048,
            system=system,
            tools=self._to_anthropic_tools(tools),
            output_config={"effort": "low"},
            messages=self._to_anthropic_messages(messages),
        )
        text_parts: List[str] = []
        tool_calls: List[ToolCall] = []
        for block in resp.content:
            if block.type == "text":
                text_parts.append(block.text)
            elif block.type == "tool_use":
                args = block.input if isinstance(block.input, dict) else json.loads(block.input)
                tool_calls.append(ToolCall(id=block.id, name=block.name, arguments=args))
        return LLMTurn(text="".join(text_parts) or None, tool_calls=tool_calls)
