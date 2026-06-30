"""MockAdapter — implements PPMAdapter by calling the demo APIs over HTTP.

This keeps the demo faithful to the "swap the adapter" story: the orchestrator
talks to a real REST surface, exactly as a ClarityAdapter would.
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional

import httpx

from .base import PPMAdapter


class MockAdapter(PPMAdapter):
    def __init__(
        self,
        base_url: str,
        api_key: Optional[str] = None,
        timeout: float = 10.0,
        client: Optional[httpx.Client] = None,
    ):
        self._base = base_url.rstrip("/")
        # An explicit client (e.g. an in-process ASGI transport) is used as-is;
        # otherwise build a real HTTP client against base_url.
        if client is not None:
            self._client = client
        else:
            headers = {"X-API-Key": api_key} if api_key else {}
            self._client = httpx.Client(base_url=self._base, headers=headers, timeout=timeout)

    @staticmethod
    def _clean(params: Dict[str, Any]) -> Dict[str, Any]:
        return {k: v for k, v in params.items() if v is not None}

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
        params = self._clean(
            {
                "status": status,
                "health": health,
                "business_unit": business_unit,
                "owner": owner,
                "over_budget": over_budget,
                "min_budget": min_budget,
                "max_budget": max_budget,
            }
        )
        resp = self._client.get("/api/ideas", params=params)
        resp.raise_for_status()
        return resp.json()

    def get_idea(self, idea_id: str) -> Optional[Dict[str, Any]]:
        resp = self._client.get(f"/api/ideas/{idea_id}")
        if resp.status_code == 404:
            return None
        resp.raise_for_status()
        return resp.json()

    def summarize_ideas(self, group_by: str) -> Dict[str, Any]:
        resp = self._client.get("/api/ideas/summary", params={"group_by": group_by})
        resp.raise_for_status()
        return resp.json()

    def get_audit_history(
        self,
        idea_id: str,
        field: Optional[str] = None,
        from_: Optional[str] = None,
        to: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        params = self._clean({"field": field, "from": from_, "to": to})
        resp = self._client.get(f"/api/ideas/{idea_id}/audit", params=params)
        resp.raise_for_status()
        return resp.json()
