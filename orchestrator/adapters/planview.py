"""PlanviewAdapter — implements PPMAdapter against Planview PPM's OData feed.

Planview Portfolios exposes an OData v3 service
(``https://<account>.pvcloud.com/odataservice/odataservice.svc``) in front of
NSQL-defined views. Unlike the demo REST APIs there is no built-in "Idea"
entity — a tenant's Demand data lives in whatever view was authored for it, so
every field this adapter reads is name-configurable (``PLANVIEW_FIELD_*`` /
``PLANVIEW_ODATA_ENTITY`` in ``orchestrator/config.py``) rather than hardcoded.
Defaults point at the stock ``WorkDimension`` view, which exists in every
tenant but only carries generic project-level columns (no budget/health
fields) — real Demand deployments will need to point these at a
purpose-built NSQL view, the same "author a query per method" requirement the
SOAP iQueryService approach would have had.

Verified against a live sandbox tenant:
- Basic auth username is ``<server>\\<username>`` (not ``<database>\\<username>``
  as some Planview docs show).
- ``$format=json`` (or ``Accept: application/json``) returns JSON; ``$filter``
  and ``$select`` work as standard OData v3.
- Key-based addressing (``WorkDimension(1)``) 404s on NSQL-backed views —
  use ``$filter=<id field> eq '<value>'`` for single-record lookups instead.

Not implemented: Planview's REST ``public-api/v1`` (e.g. ``/project/{id}``),
which needs OAuth2 client-credentials and could not be validated against the
sandbox (no client id/secret available, and the tenant's Swagger page wasn't
reachable at the documented paths). The OData path above is sufficient for
the PPMAdapter interface, so REST enrichment is left as future work — add it
behind the same interface once a tenant's REST access is confirmed.
"""
from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional

import httpx

from .base import PPMAdapter

logger = logging.getLogger("orchestrator.adapters.planview")

_VALID_GROUP_BY = {"status", "health", "business_unit"}


class PlanviewAdapter(PPMAdapter):
    def __init__(
        self,
        odata_base: str,
        username: str,
        password: str,
        entity: str = "WorkDimension",
        audit_entity: Optional[str] = None,
        field_id: str = "structure_code",
        field_name: str = "description",
        field_status: str = "Investment_Status",
        field_health: str = "Manager_Assessment",
        field_owner: str = "Work_Manager",
        field_business_unit: Optional[str] = None,
        field_budget: Optional[str] = None,
        timeout: float = 20.0,
        client: Optional[httpx.Client] = None,
    ):
        self._entity = entity
        self._audit_entity = audit_entity
        self._field_id = field_id
        self._field_name = field_name
        self._field_status = field_status
        self._field_health = field_health
        self._field_owner = field_owner
        self._field_business_unit = field_business_unit
        self._field_budget = field_budget
        if not field_budget:
            logger.warning(
                "PLANVIEW_FIELD_BUDGET is not configured; budgets/variance will read as 0 "
                "until it's pointed at a real budget field for this tenant."
            )
        if client is not None:
            self._client = client
        else:
            self._client = httpx.Client(
                base_url=odata_base.rstrip("/"),
                auth=(username, password),
                headers={"Accept": "application/json"},
                timeout=timeout,
            )

    @staticmethod
    def _escape(value: str) -> str:
        # OData string literals escape an embedded quote by doubling it.
        return value.replace("'", "''")

    def _odata_get(self, entity: str, filter_clause: Optional[str]) -> List[Dict[str, Any]]:
        params: Dict[str, str] = {"$format": "json"}
        if filter_clause:
            params["$filter"] = filter_clause
        resp = self._client.get(f"/{entity}", params=params)
        resp.raise_for_status()
        return resp.json().get("value", [])

    def _to_idea(self, row: Dict[str, Any]) -> Dict[str, Any]:
        raw_budget = row.get(self._field_budget) if self._field_budget else None
        budget = float(raw_budget) if isinstance(raw_budget, (int, float)) else 0.0
        # No quarterly-estimate source confirmed in the base OData view; a
        # tenant with real Demand fields should extend this once known.
        quarterly = {"Q1": 0.0, "Q2": 0.0, "Q3": 0.0, "Q4": 0.0}
        total = sum(quarterly.values())
        business_unit = row.get(self._field_business_unit) if self._field_business_unit else None
        return {
            "idea_id": row.get(self._field_id),
            "name": row.get(self._field_name),
            "status": row.get(self._field_status) or "",
            "business_unit": business_unit or "",
            "owner": row.get(self._field_owner) or "",
            "annual_approved_budget": budget,
            "quarterly_estimates": quarterly,
            "health": row.get(self._field_health) or "",
            "issues": [],
            "risks": [],
            "created_date": row.get("schedule_start") or "",
            "last_updated": row.get("schedule_finish") or "",
            "total_quarterly_estimate": total,
            "budget_variance": budget - total,
        }

    def list_ideas(
        self,
        status: Optional[str] = None,
        health: Optional[str] = None,
        business_unit: Optional[str] = None,
        owner: Optional[str] = None,
        over_budget: Optional[bool] = None,
        min_budget: Optional[float] = None,
        max_budget: Optional[float] = None,
    ) -> List[Dict[str, Any]]:
        clauses = []
        if status:
            clauses.append(f"{self._field_status} eq '{self._escape(status)}'")
        if health:
            clauses.append(f"{self._field_health} eq '{self._escape(health)}'")
        if owner:
            clauses.append(f"{self._field_owner} eq '{self._escape(owner)}'")
        if business_unit and self._field_business_unit:
            clauses.append(f"{self._field_business_unit} eq '{self._escape(business_unit)}'")
        rows = self._odata_get(self._entity, " and ".join(clauses) if clauses else None)
        ideas = [self._to_idea(r) for r in rows]

        # Budget/variance are computed client-side (not OData-filterable here).
        def keep(idea: Dict[str, Any]) -> bool:
            if over_budget is not None and (idea["budget_variance"] < 0) != over_budget:
                return False
            if min_budget is not None and idea["annual_approved_budget"] < min_budget:
                return False
            if max_budget is not None and idea["annual_approved_budget"] > max_budget:
                return False
            return True

        return [i for i in ideas if keep(i)]

    def get_idea(self, idea_id: str) -> Optional[Dict[str, Any]]:
        rows = self._odata_get(self._entity, f"{self._field_id} eq '{self._escape(idea_id)}'")
        if not rows:
            return None
        return self._to_idea(rows[0])

    def summarize_ideas(self, group_by: str) -> Dict[str, Any]:
        if group_by not in _VALID_GROUP_BY:
            raise ValueError(f"group_by must be one of {sorted(_VALID_GROUP_BY)}")
        buckets: Dict[str, Dict[str, Any]] = {}
        for idea in self.list_ideas():
            key = idea.get(group_by) or ""
            bucket = buckets.setdefault(
                key,
                {"group": key, "count": 0, "total_approved_budget": 0.0, "total_quarterly_estimate": 0.0},
            )
            bucket["count"] += 1
            bucket["total_approved_budget"] += idea["annual_approved_budget"]
            bucket["total_quarterly_estimate"] += idea["total_quarterly_estimate"]
        return {"group_by": group_by, "buckets": sorted(buckets.values(), key=lambda b: b["group"])}

    def get_audit_history(
        self,
        idea_id: str,
        field: Optional[str] = None,
        from_: Optional[str] = None,
        to: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        if not self._audit_entity:
            raise NotImplementedError(
                "get_audit_history requires PLANVIEW_ODATA_AUDIT_ENTITY: Planview has no "
                "generic audit-trail OData view, so one must be authored for this tenant "
                "(expected columns: idea_id, field, old_value, new_value, changed_by, changed_date)."
            )
        clauses = [f"{self._field_id} eq '{self._escape(idea_id)}'"]
        if field:
            clauses.append(f"field eq '{self._escape(field)}'")
        if from_:
            clauses.append(f"changed_date ge datetime'{self._escape(from_)}'")
        if to:
            clauses.append(f"changed_date le datetime'{self._escape(to)}'")
        rows = self._odata_get(self._audit_entity, " and ".join(clauses))
        rows.sort(key=lambda r: r.get("changed_date") or "", reverse=True)
        return rows
