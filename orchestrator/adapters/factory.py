"""Build a configured PPMAdapter by name (backend-configurable, swappable at runtime)."""
from __future__ import annotations

from ..config import settings
from .base import PPMAdapter

ADAPTER_NAMES = ("mock", "planview")


def build_adapter(name: str | None = None) -> PPMAdapter:
    name = (name or settings.ppm_adapter).lower()
    if name == "mock":
        from .mock import MockAdapter

        return MockAdapter(settings.demo_api_base, settings.demo_api_key)
    if name == "planview":
        from .planview import PlanviewAdapter

        if not (settings.planview_odata_base and settings.planview_username and settings.planview_password):
            raise ValueError(
                "PLANVIEW_ODATA_BASE, PLANVIEW_USERNAME, and PLANVIEW_PASSWORD must be set "
                "to use the planview adapter."
            )
        return PlanviewAdapter(
            odata_base=settings.planview_odata_base,
            username=settings.planview_username,
            password=settings.planview_password,
            entity=settings.planview_entity,
            audit_entity=settings.planview_audit_entity,
            field_id=settings.planview_field_id,
            field_name=settings.planview_field_name,
            field_status=settings.planview_field_status,
            field_health=settings.planview_field_health,
            field_owner=settings.planview_field_owner,
            field_business_unit=settings.planview_field_business_unit,
            field_budget=settings.planview_field_budget,
        )
    raise ValueError(f"Unknown adapter '{name}'. Use one of {ADAPTER_NAMES}.")
