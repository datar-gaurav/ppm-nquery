"""Tool/function contract (BRD §7.2).

Tool names map 1:1 to PPMAdapter methods. Schemas are provider-neutral
(``name`` / ``description`` / ``parameters`` as JSON Schema); each LLM client
converts them to its own wire format.
"""
from __future__ import annotations

from typing import Any, Dict, List

from .adapters.base import PPMAdapter

TOOLS: List[Dict[str, Any]] = [
    {
        "name": "list_ideas",
        "description": (
            "List demand ideas, optionally filtered. Use over_budget=true for "
            "'over budget' questions, health='Red' for health questions, and the "
            "status/business_unit/owner filters as needed. Returns each idea with "
            "computed total_quarterly_estimate and budget_variance (negative = over budget)."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "status": {
                    "type": "string",
                    "enum": ["Draft", "Submitted", "Approved", "On Hold", "Rejected", "Converted"],
                },
                "health": {"type": "string", "enum": ["Green", "Amber", "Red"]},
                "business_unit": {"type": "string"},
                "owner": {"type": "string"},
                "over_budget": {"type": "boolean"},
                "min_budget": {"type": "number"},
                "max_budget": {"type": "number"},
            },
            "additionalProperties": False,
        },
    },
    {
        "name": "get_idea",
        "description": (
            "Get the full detail of a single idea by its ID (e.g. IDEA-1001), "
            "including financials, health, issues, and risks. Resolve idea names "
            "to IDs using the roster in the system prompt before calling."
        ),
        "parameters": {
            "type": "object",
            "properties": {"idea_id": {"type": "string"}},
            "required": ["idea_id"],
            "additionalProperties": False,
        },
    },
    {
        "name": "summarize_ideas",
        "description": (
            "Portfolio-level aggregates grouped by a field. Returns count, "
            "total_approved_budget and total_quarterly_estimate per group."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "group_by": {"type": "string", "enum": ["status", "health", "business_unit"]}
            },
            "required": ["group_by"],
            "additionalProperties": False,
        },
    },
    {
        "name": "get_audit_history",
        "description": (
            "Change history for one idea, newest first. Use the field filter for "
            "questions about a specific field's history: 'annual_approved_budget' "
            "for budget-over-time questions, 'quarterly_estimates.Q3' for a quarter "
            "estimate, 'health' or 'status' for those. Omit field to get all changes."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "idea_id": {"type": "string"},
                "field": {"type": "string"},
                "from": {"type": "string", "description": "ISO date lower bound"},
                "to": {"type": "string", "description": "ISO date upper bound"},
            },
            "required": ["idea_id"],
            "additionalProperties": False,
        },
    },
]


def dispatch(adapter: PPMAdapter, name: str, args: Dict[str, Any]) -> Any:
    """Execute a tool call against the adapter. Returns JSON-serialisable data."""
    if name == "list_ideas":
        return adapter.list_ideas(
            status=args.get("status"),
            health=args.get("health"),
            business_unit=args.get("business_unit"),
            owner=args.get("owner"),
            over_budget=args.get("over_budget"),
            min_budget=args.get("min_budget"),
            max_budget=args.get("max_budget"),
        )
    if name == "get_idea":
        idea = adapter.get_idea(args["idea_id"])
        return idea if idea is not None else {"error": f"No idea found with id {args.get('idea_id')}"}
    if name == "summarize_ideas":
        return adapter.summarize_ideas(args["group_by"])
    if name == "get_audit_history":
        return adapter.get_audit_history(
            args["idea_id"],
            field=args.get("field"),
            from_=args.get("from"),
            to=args.get("to"),
        )
    return {"error": f"Unknown tool {name}"}
