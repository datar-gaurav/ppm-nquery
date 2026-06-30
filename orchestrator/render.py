"""Deterministic render-block builder.

The LLM writes the natural-language answer; the visual ``render`` block is built
here directly from the API data so it is always grounded (never fabricated).
"""
from __future__ import annotations

from typing import Any, Dict, List, Tuple

# Executions: ordered list of (tool_name, args, result) run during a chat turn.
Execution = Tuple[str, Dict[str, Any], Any]

NONE_RENDER = {"type": "none"}

_NUMERIC_FIELDS_PREFIX = ("annual_approved_budget", "quarterly_estimates.")


def build_render(executions: List[Execution]) -> Dict[str, Any]:
    # Prefer audit (time-series story), then lists, then summaries, then detail.
    for name, args, result in reversed(executions):
        if name == "get_audit_history" and isinstance(result, list):
            return _render_audit(args, result)
    for name, args, result in reversed(executions):
        if name == "list_ideas" and isinstance(result, list) and result:
            return _render_idea_table(result)
    for name, args, result in reversed(executions):
        if name == "summarize_ideas" and isinstance(result, dict):
            return _render_summary(result)
    for name, args, result in reversed(executions):
        if name == "get_idea" and isinstance(result, dict) and "error" not in result:
            return _render_idea_table([result])
    return NONE_RENDER


def _render_idea_table(ideas: List[Dict[str, Any]]) -> Dict[str, Any]:
    columns = [
        "Idea ID",
        "Name",
        "Status",
        "Health",
        "Approved Budget",
        "Est. Total",
        "Variance",
    ]
    rows = [
        [
            i.get("idea_id"),
            i.get("name"),
            i.get("status"),
            i.get("health"),
            i.get("annual_approved_budget"),
            i.get("total_quarterly_estimate"),
            i.get("budget_variance"),
        ]
        for i in ideas
    ]
    return {"type": "table", "columns": columns, "rows": rows}


def _render_summary(summary: Dict[str, Any]) -> Dict[str, Any]:
    buckets = summary.get("buckets", [])
    labels = [b["group"] for b in buckets]
    return {
        "type": "bar_chart",
        "title": f"Ideas by {summary.get('group_by', 'group')}",
        "labels": labels,
        "series": [
            {"name": "Count", "values": [b["count"] for b in buckets]},
            {
                "name": "Approved Budget",
                "values": [b["total_approved_budget"] for b in buckets],
            },
        ],
    }


def _is_numeric_field(field: str | None) -> bool:
    return bool(field) and field.startswith(_NUMERIC_FIELDS_PREFIX)


def _render_audit(args: Dict[str, Any], entries: List[Dict[str, Any]]) -> Dict[str, Any]:
    # Single numeric field => value-over-time line chart.
    fields = {e["field"] for e in entries}
    single_field = next(iter(fields)) if len(fields) == 1 else None
    numeric = single_field is not None and _is_numeric_field(single_field) and all(
        isinstance(e.get("new_value"), (int, float)) for e in entries
    )
    if numeric and entries:
        # entries are newest-first; chart oldest-first.
        chron = sorted(entries, key=lambda e: e["changed_date"])
        labels: List[str] = []
        values: List[float] = []
        first = chron[0]
        if isinstance(first.get("old_value"), (int, float)):
            labels.append(_date_label(first["changed_date"], prefix="before "))
            values.append(first["old_value"])
        for e in chron:
            labels.append(_date_label(e["changed_date"]))
            values.append(e["new_value"])
        return {
            "type": "line_chart",
            "title": f"{single_field} over time ({entries[0]['idea_id']})",
            "labels": labels,
            "series": [{"name": single_field, "values": values}],
        }
    # Otherwise a change-log table.
    columns = ["Date", "Field", "Old", "New", "Changed By", "Comment"]
    rows = [
        [
            _date_label(e["changed_date"]),
            e["field"],
            e.get("old_value"),
            e.get("new_value"),
            e.get("changed_by"),
            e.get("comment"),
        ]
        for e in entries
    ]
    return {"type": "table", "columns": columns, "rows": rows}


def _date_label(iso: str, prefix: str = "") -> str:
    return prefix + (iso[:10] if iso else "")
