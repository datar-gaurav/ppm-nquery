"""Demo API #2 — Audit History API."""
from __future__ import annotations

from typing import List, Optional

from fastapi import APIRouter, Depends, Query

from ..auth import require_api_key
from ..models import AuditEntry
from .. import store

router = APIRouter(prefix="/api", tags=["audit"], dependencies=[Depends(require_api_key)])


@router.get("/ideas/{idea_id}/audit", response_model=List[AuditEntry])
def idea_audit(
    idea_id: str,
    field: Optional[str] = None,
    from_: Optional[str] = Query(default=None, alias="from"),
    to: Optional[str] = None,
) -> List[AuditEntry]:
    return store.audit_for_idea(idea_id, field=field, date_from=from_, date_to=to)


@router.get("/audit", response_model=List[AuditEntry])
def cross_idea_audit(
    idea_id: Optional[str] = None,
    field: Optional[str] = None,
    changed_by: Optional[str] = None,
    from_: Optional[str] = Query(default=None, alias="from"),
    to: Optional[str] = None,
) -> List[AuditEntry]:
    return store.query_audit(
        idea_id=idea_id,
        field=field,
        changed_by=changed_by,
        date_from=from_,
        date_to=to,
    )
