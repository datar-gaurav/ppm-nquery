"""Demo API #1 — Demand (Idea) Details API."""
from __future__ import annotations

from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query

from ..auth import require_api_key
from ..models import Idea, SummaryResponse
from .. import store

router = APIRouter(prefix="/api/ideas", tags=["ideas"], dependencies=[Depends(require_api_key)])


@router.get("", response_model=List[Idea])
def list_ideas(
    status: Optional[str] = None,
    health: Optional[str] = None,
    business_unit: Optional[str] = None,
    owner: Optional[str] = None,
    over_budget: Optional[bool] = None,
    min_budget: Optional[float] = None,
    max_budget: Optional[float] = None,
) -> List[Idea]:
    return store.list_ideas(
        status=status,
        health=health,
        business_unit=business_unit,
        owner=owner,
        over_budget=over_budget,
        min_budget=min_budget,
        max_budget=max_budget,
    )


@router.get("/summary", response_model=SummaryResponse)
def summary(group_by: str = Query("status")) -> SummaryResponse:
    try:
        return store.summarize(group_by)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.get("/{idea_id}", response_model=Idea)
def get_idea(idea_id: str) -> Idea:
    idea = store.get_idea(idea_id)
    if idea is None:
        raise HTTPException(status_code=404, detail=f"Idea {idea_id} not found")
    return idea
