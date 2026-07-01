"""Ollama implementation of the LLM client (local models, no API key).

Uses Ollama's native /api/chat endpoint with tool calling. Selected when
LLM_PROVIDER=ollama. Requires a local Ollama server (default
http://localhost:11434) with a tool-calling-capable model pulled, e.g.
`ollama pull llama3.1`.
"""
from __future__ import annotations

import uuid
from typing import Any, Dict, List

import httpx

from .base import LLMClient, LLMTurn, ToolCall


class OllamaClient(LLMClient):
    def __init__(self, base_url: str, model: str, timeout: float = 60.0):
        self._client = httpx.Client(base_url=base_url.rstrip("/"), timeout=timeout)
        self._model = model

    @property
    def model(self) -> str:
        return self._model

    @staticmethod
    def _to_ollama_tools(tools: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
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
    def _to_ollama_messages(system: str, messages: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        out: List[Dict[str, Any]] = [{"role": "system", "content": system}]
        for m in messages:
            role = m["role"]
            if role == "user":
                out.append({"role": "user", "content": m["content"]})
            elif role == "assistant":
                msg: Dict[str, Any] = {"role": "assistant", "content": m.get("text") or ""}
                if m.get("tool_calls"):
                    msg["tool_calls"] = [
                        {"function": {"name": tc.name, "arguments": tc.arguments}}
                        for tc in m["tool_calls"]
                    ]
                out.append(msg)
            elif role == "tool":
                out.append(
                    {
                        "role": "tool",
                        "content": m["content"],
                        "tool_name": m.get("name", ""),
                    }
                )
        return out

    def run(
        self,
        system: str,
        messages: List[Dict[str, Any]],
        tools: List[Dict[str, Any]],
    ) -> LLMTurn:
        resp = self._client.post(
            "/api/chat",
            json={
                "model": self._model,
                "messages": self._to_ollama_messages(system, messages),
                "tools": self._to_ollama_tools(tools),
                "stream": False,
            },
        )
        resp.raise_for_status()
        message = resp.json()["message"]
        tool_calls: List[ToolCall] = [
            ToolCall(
                id=str(uuid.uuid4()),
                name=tc["function"]["name"],
                arguments=tc["function"].get("arguments") or {},
            )
            for tc in message.get("tool_calls") or []
        ]
        return LLMTurn(text=message.get("content") or None, tool_calls=tool_calls)
