"""Provider-neutral LLM client interface.

The orchestrator runs a tool-calling loop against this interface. Messages and
tools use a neutral shape; each concrete client converts to its provider wire
format. This keeps the orchestrator independent of the LLM vendor.

Neutral message shapes (list of dicts):
  {"role": "user", "content": "..."}
  {"role": "assistant", "text": "...", "tool_calls": [ToolCall, ...]}
  {"role": "tool", "tool_call_id": "...", "name": "...", "content": "<json>"}
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional


@dataclass
class ToolCall:
    id: str
    name: str
    arguments: Dict[str, Any]


@dataclass
class LLMTurn:
    text: Optional[str] = None
    tool_calls: List[ToolCall] = field(default_factory=list)


class LLMClient(ABC):
    @property
    @abstractmethod
    def model(self) -> str:
        ...

    @abstractmethod
    def run(
        self,
        system: str,
        messages: List[Dict[str, Any]],
        tools: List[Dict[str, Any]],
    ) -> LLMTurn:
        """One model turn: may return text and/or tool calls."""
