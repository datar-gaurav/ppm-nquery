"""PPMAdapter interface — the tool-agnostic boundary.

The orchestrator never talks to a PPM tool directly; it calls this interface.
``MockAdapter`` is used for the demo. A future ``ClarityAdapter`` /
``PlanviewAdapter`` would implement the same methods against a real backend,
with no change required in the orchestrator.
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional


class PPMAdapter(ABC):
    @abstractmethod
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
        ...

    @abstractmethod
    def get_idea(self, idea_id: str) -> Optional[Dict[str, Any]]:
        ...

    @abstractmethod
    def summarize_ideas(self, group_by: str) -> Dict[str, Any]:
        ...

    @abstractmethod
    def get_audit_history(
        self,
        idea_id: str,
        field: Optional[str] = None,
        from_: Optional[str] = None,
        to: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        ...
