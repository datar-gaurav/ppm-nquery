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
    # LLM provider: "anthropic" (default), "openai", or "ollama".
    llm_provider: str = (_env("LLM_PROVIDER", "anthropic") or "anthropic").lower()
    anthropic_api_key: str | None = _env("ANTHROPIC_API_KEY")
    openai_api_key: str | None = _env("OPENAI_API_KEY")
    # Default models per provider (override with LLM_MODEL).
    anthropic_model: str = _env("LLM_MODEL", "claude-opus-4-8")
    openai_model: str = _env("LLM_MODEL", "gpt-4o")
    ollama_model: str = _env("LLM_MODEL", "llama3.1")
    # Local Ollama server (only used when LLM_PROVIDER=ollama).
    ollama_base_url: str = _env("OLLAMA_BASE_URL", "http://localhost:11434")
    # Where the orchestrator reaches the demo APIs (the adapter target).
    demo_api_base: str = _env("DEMO_API_BASE", "http://localhost:8001")
    demo_api_key: str | None = _env("DEMO_API_KEY")
    # Cap on agentic tool-calling rounds per chat turn.
    max_tool_rounds: int = int(_env("MAX_TOOL_ROUNDS", "4"))

    # PPM backend adapter: "mock" (default, talks to the demo APIs) or "planview".
    ppm_adapter: str = (_env("PPM_ADAPTER", "mock") or "mock").lower()

    # Planview PPM OData feed (used when PPM_ADAPTER=planview or switched to at
    # runtime). e.g. https://<account>.pvcloud.com/odataservice/odataservice.svc
    planview_odata_base: str | None = _env("PLANVIEW_ODATA_BASE")
    # Basic auth credentials — Planview expects "<server>\\<username>" as the
    # username (confirmed against a live tenant; some docs show "<database>\\<username>").
    planview_username: str | None = _env("PLANVIEW_USERNAME")
    planview_password: str | None = _env("PLANVIEW_PASSWORD")
    # OData entity/view backing list_ideas/get_idea (a WorkDimension-shaped view
    # by default). A tenant's real Demand data usually lives in a custom NSQL
    # view authored for this integration — point this at that view's name.
    planview_entity: str = _env("PLANVIEW_ODATA_ENTITY", "WorkDimension") or "WorkDimension"
    # OData entity/view backing get_audit_history. No default: Planview has no
    # generic audit-trail OData view, so this must be authored per tenant and
    # is expected to expose idea_id/field/old_value/new_value/changed_by/changed_date.
    planview_audit_entity: str | None = _env("PLANVIEW_ODATA_AUDIT_ENTITY")
    # Field-name mapping: our Idea shape -> the OData view's property names.
    planview_field_id: str = _env("PLANVIEW_FIELD_ID", "structure_code") or "structure_code"
    planview_field_name: str = _env("PLANVIEW_FIELD_NAME", "description") or "description"
    planview_field_status: str = (
        _env("PLANVIEW_FIELD_STATUS", "Investment_Status") or "Investment_Status"
    )
    planview_field_health: str = (
        _env("PLANVIEW_FIELD_HEALTH", "Manager_Assessment") or "Manager_Assessment"
    )
    planview_field_owner: str = _env("PLANVIEW_FIELD_OWNER", "Work_Manager") or "Work_Manager"
    # No defaults: not present on the stock WorkDimension view, tenant-specific.
    planview_field_business_unit: str | None = _env("PLANVIEW_FIELD_BUSINESS_UNIT")
    planview_field_budget: str | None = _env("PLANVIEW_FIELD_BUDGET")


settings = Settings()
