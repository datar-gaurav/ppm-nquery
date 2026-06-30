"""Orchestrator configuration, loaded from environment / .env."""
from __future__ import annotations

import os
from dataclasses import dataclass

try:  # Load a local .env if python-dotenv is available.
    from dotenv import load_dotenv

    load_dotenv()
except Exception:  # pragma: no cover - dotenv is optional
    pass


def _env(name: str, default: str | None = None) -> str | None:
    """Like os.getenv, but treats an empty string as unset."""
    value = os.getenv(name)
    return value if value not in (None, "") else default


@dataclass
class Settings:
    # LLM provider: "anthropic" (default) or "openai".
    llm_provider: str = (_env("LLM_PROVIDER", "anthropic") or "anthropic").lower()
    anthropic_api_key: str | None = _env("ANTHROPIC_API_KEY")
    openai_api_key: str | None = _env("OPENAI_API_KEY")
    # Default models per provider (override with LLM_MODEL).
    anthropic_model: str = _env("LLM_MODEL", "claude-opus-4-8")
    openai_model: str = _env("LLM_MODEL", "gpt-4o")
    # Where the orchestrator reaches the demo APIs (the adapter target).
    demo_api_base: str = _env("DEMO_API_BASE", "http://localhost:8001")
    demo_api_key: str | None = _env("DEMO_API_KEY")
    # Cap on agentic tool-calling rounds per chat turn.
    max_tool_rounds: int = int(_env("MAX_TOOL_ROUNDS", "4"))


settings = Settings()
