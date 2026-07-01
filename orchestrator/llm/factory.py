"""Build the configured LLM client (provider-configurable)."""
from __future__ import annotations

from ..config import settings
from .base import LLMClient


def build_llm_client() -> LLMClient:
    provider = settings.llm_provider
    if provider == "anthropic":
        from .anthropic_client import AnthropicClient

        return AnthropicClient(settings.anthropic_api_key, settings.anthropic_model)
    if provider == "openai":
        from .openai_client import OpenAIClient

        return OpenAIClient(settings.openai_api_key, settings.openai_model)
    if provider == "ollama":
        from .ollama_client import OllamaClient

        return OllamaClient(settings.ollama_base_url, settings.ollama_model)
    raise ValueError(
        f"Unknown LLM_PROVIDER '{provider}'. Use 'anthropic', 'openai', or 'ollama'."
    )
