"""In-memory data store seeded from local JSON fixtures.

Loads ideas and audit entries once at import time and exposes helpers that
apply filtering and compute the derived fields documented in the BRD
(`total_quarterly_estimate`, `budget_variance`).
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Dict, List, Optional

from .models import AuditEntry, Idea, SummaryBucket, SummaryResponse

_DATA_DIR = Path(__file__).parent / "data"


def _load_ideas() -> Dict[str, Idea]:
    raw = json.loads((_DATA_DIR / "ideas.json").read_text())
    ideas: Dict[str, Idea] = {}
    for item in raw:
        idea = Idea(**item)
        _fill_computed(idea)
        ideas[idea.idea_id] = idea
    return ideas


def _load_audit() -> List[AuditEntry]:
    raw = json.loads((_DATA_DIR / "audit.json").read_text())
    return [AuditEntry(**item) for item in raw]


def _fill_computed(idea: Idea) -> None:
    q = idea.quarterly_estimates
    total = q.Q1 + q.Q2 + q.Q3 + q.Q4
    idea.total_quarterly_estimate = total
    idea.budget_variance = idea.annual_approved_budget - total


_IDEAS: Dict[str, Idea] = _load_ideas()
_AUDIT: List[AuditEntry] = _load_audit()

# Statuses that count as "active" for portfolio aggregates.
ACTIVE_STATUSES = {"Draft", "Submitted", "Approved", "On Hold"}


def get_idea(idea_id: str) -> Optional[Idea]:
    return _IDEAS.get(idea_id)


def list_ideas(
    status: Optional[str] = None,
    health: Optional[str] = None,
    business_unit: Optional[str] = None,
    owner: Optional[str] = None,
    over_budget: Optional[bool] = None,
    min_budget: Optional[float] = None,
    max_budget: Optional[float] = None,
) -> List[Idea]:
    result = list(_IDEAS.values())

    def keep(idea: Idea) -> bool:
        if status and idea.status.lower() != status.lower():
            return False
        if health and idea.health.lower() != health.lower():
            return False
        if business_unit and idea.business_unit.lower() != business_unit.lower():
            return False
        if owner and idea.owner.lower() != owner.lower():
            return False
        if over_budget is not None:
            is_over = (idea.budget_variance or 0) < 0
            if is_over != over_budget:
                return False
        if min_budget is not None and idea.annual_approved_budget < min_budget:
            return False
        if max_budget is not None and idea.annual_approved_budget > max_budget:
            return False
        return True

    return [idea for idea in result if keep(idea)]


def summarize(group_by: str) -> SummaryResponse:
    valid = {"status", "health", "business_unit"}
    if group_by not in valid:
        raise ValueError(f"group_by must be one of {sorted(valid)}")

    buckets: Dict[str, SummaryBucket] = {}
    for idea in _IDEAS.values():
        key = getattr(idea, group_by)
        bucket = buckets.get(key)
        if bucket is None:
            bucket = SummaryBucket(
                group=key, count=0, total_approved_budget=0, total_quarterly_estimate=0
            )
            buckets[key] = bucket
        bucket.count += 1
        bucket.total_approved_budget += idea.annual_approved_budget
        bucket.total_quarterly_estimate += idea.total_quarterly_estimate or 0

    ordered = sorted(buckets.values(), key=lambda b: b.group)
    return SummaryResponse(group_by=group_by, buckets=ordered)


def audit_for_idea(
    idea_id: str,
    field: Optional[str] = None,
    date_from: Optional[str] = None,
    date_to: Optional[str] = None,
) -> List[AuditEntry]:
    return _query_audit(
        idea_id=idea_id, field=field, date_from=date_from, date_to=date_to
    )


def query_audit(
    idea_id: Optional[str] = None,
    field: Optional[str] = None,
    changed_by: Optional[str] = None,
    date_from: Optional[str] = None,
    date_to: Optional[str] = None,
) -> List[AuditEntry]:
    return _query_audit(
        idea_id=idea_id,
        field=field,
        changed_by=changed_by,
        date_from=date_from,
        date_to=date_to,
    )


def _query_audit(
    idea_id: Optional[str] = None,
    field: Optional[str] = None,
    changed_by: Optional[str] = None,
    date_from: Optional[str] = None,
    date_to: Optional[str] = None,
) -> List[AuditEntry]:
    def keep(e: AuditEntry) -> bool:
        if idea_id and e.idea_id != idea_id:
            return False
        if field and e.field.lower() != field.lower():
            return False
        if changed_by and e.changed_by.lower() != changed_by.lower():
            return False
        if date_from and e.changed_date < date_from:
            return False
        if date_to and e.changed_date > date_to:
            return False
        return True

    entries = [e for e in _AUDIT if keep(e)]
    # Newest first.
    entries.sort(key=lambda e: e.changed_date, reverse=True)
    return entries
