"""Tests for the Ollama LLM client: message/tool conversion + response parsing.

No live Ollama server required — httpx.MockTransport stands in for /api/chat.
"""
from __future__ import annotations

import httpx

from orchestrator.llm.base import ToolCall
from orchestrator.llm.ollama_client import OllamaClient

TOOLS = [
    {
        "name": "list_ideas",
        "description": "List demand ideas, optionally filtered.",
        "parameters": {"type": "object", "properties": {}},
    }
]


def test_to_ollama_tools_shape():
    out = OllamaClient._to_ollama_tools(TOOLS)
    assert out == [
        {
            "type": "function",
            "function": {
                "name": "list_ideas",
                "description": "List demand ideas, optionally filtered.",
                "parameters": {"type": "object", "properties": {}},
            },
        }
    ]


def test_to_ollama_messages_round_trip():
    messages = [
        {"role": "user", "content": "Which ideas are over budget?"},
        {
            "role": "assistant",
            "text": None,
            "tool_calls": [ToolCall(id="abc", name="list_ideas", arguments={"over_budget": True})],
        },
        {"role": "tool", "tool_call_id": "abc", "name": "list_ideas", "content": "[]"},
    ]
    out = OllamaClient._to_ollama_messages("system prompt", messages)
    assert out[0] == {"role": "system", "content": "system prompt"}
    assert out[1] == {"role": "user", "content": "Which ideas are over budget?"}
    assert out[2] == {
        "role": "assistant",
        "content": "",
        "tool_calls": [{"function": {"name": "list_ideas", "arguments": {"over_budget": True}}}],
    }
    assert out[3] == {"role": "tool", "content": "[]", "tool_name": "list_ideas"}


def _client_with_response(payload: dict) -> OllamaClient:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=payload)

    client = OllamaClient("http://localhost:11434", "llama3.1")
    client._client = httpx.Client(
        base_url="http://localhost:11434", transport=httpx.MockTransport(handler)
    )
    return client


def test_run_parses_tool_calls():
    client = _client_with_response(
        {
            "message": {
                "role": "assistant",
                "content": "",
                "tool_calls": [
                    {"function": {"name": "list_ideas", "arguments": {"over_budget": True}}}
                ],
            }
        }
    )
    turn = client.run("system", [{"role": "user", "content": "hi"}], TOOLS)
    assert turn.text is None
    assert len(turn.tool_calls) == 1
    assert turn.tool_calls[0].name == "list_ideas"
    assert turn.tool_calls[0].arguments == {"over_budget": True}
    assert turn.tool_calls[0].id  # a synthetic id is always assigned


def test_run_parses_text_only():
    client = _client_with_response({"message": {"role": "assistant", "content": "Hello!"}})
    turn = client.run("system", [{"role": "user", "content": "hi"}], TOOLS)
    assert turn.text == "Hello!"
    assert turn.tool_calls == []
