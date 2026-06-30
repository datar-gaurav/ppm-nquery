"""Pydantic models for the Demand (Idea) Details and Audit History APIs."""
from __future__ import annotations

from typing import List, Optional, Union

from pydantic import BaseModel


class Issue(BaseModel):
    id: str
    description: str
    severity: str
    status: str


class Risk(BaseModel):
    id: str
    description: str
    probability: str
    impact: str
    status: str


class QuarterlyEstimates(BaseModel):
    Q1: float
    Q2: float
    Q3: float
    Q4: float


class Idea(BaseModel):
    idea_id: str
    name: str
    status: str
    business_unit: str
    owner: str
    annual_approved_budget: float
    quarterly_estimates: QuarterlyEstimates
    health: str
    issues: List[Issue] = []
    risks: List[Risk] = []
    created_date: str
    last_updated: str
    # Derived/computed helper fields (filled in by the API layer).
    total_quarterly_estimate: Optional[float] = None
    budget_variance: Optional[float] = None


class AuditEntry(BaseModel):
    audit_id: str
    idea_id: str
    field: str
    old_value: Union[str, float, None] = None
    new_value: Union[str, float, None] = None
    changed_by: str
    changed_date: str
    comment: Optional[str] = None


class SummaryBucket(BaseModel):
    group: str
    count: int
    total_approved_budget: float
    total_quarterly_estimate: float


class SummaryResponse(BaseModel):
    group_by: str
    buckets: List[SummaryBucket]
