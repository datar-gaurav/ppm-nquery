# Business Requirements Document (BRD)
## Natural-Language Demand Management Chatbot — PPM AI Plugin (Concept 1)

| | |
|---|---|
| **Document** | BRD — NL Demand Management Chatbot |
| **Version** | 1.0 |
| **Date** | 2026-06-29 |
| **Author** | Gaurav Datar |
| **Status** | Draft for implementation |
| **Implementation target** | Hackathon prototype, buildable via Claude Code |

---

## 1. Purpose

This document specifies the requirements for a **vendor-neutral, natural-language chatbot** that lets users query Project & Portfolio Management (PPM) data — starting with the **Demand Management** domain — in plain English, instead of navigating a click-heavy tool UI such as Broadcom Clarity.

The prototype consists of three parts:

1. **Demo API #1 — Demand (Idea) Details API**: serves key demand-management fields for a set of test Ideas.
2. **Demo API #2 — Audit History API**: serves the change history for those Ideas so users can see how values evolved over time.
3. **Chatbot interface**: a conversational front end that interprets a user's natural-language question, calls the appropriate API(s), and returns a clear answer with inline tables/charts.

This BRD is written so it can be handed directly to Claude Code to scaffold and implement the working prototype.

---

## 2. Background & Problem Statement

PPM tools like Clarity are data-rich but **insight-poor and click-heavy**. To answer a simple question — *"Which ideas are over budget?"* or *"How did the Q3 estimate for this idea change?"* — a user must navigate multiple screens, apply filters, open sub-objects, and read audit logs manually.

Supporting evidence:
- **47%** of teams report they do not have access to real-time project KPIs.
- **50%** spend a day or more each month manually collating status information.
- Knowledge workers spend up to **60%** of their time on "work about work" (chasing status, switching tools).

**Opportunity:** A natural-language layer that sits on top of the PPM data model removes the navigation burden — the user asks, the system answers — and because it is a thin plugin over standard REST APIs, it can work across Clarity, Planview, or any tool with an API.

**Differentiation:** Planview already ships an NL assistant ("Anvi"), but it is locked to Planview. Clarity has **no** equivalent. This concept is positioned as **tool-agnostic** — the same chatbot front end can point at any PPM backend by swapping the API adapter.

---

## 3. Scope

### 3.1 In Scope (Prototype)
- Two mock REST APIs (Demand Details, Audit History) with realistic seeded test data.
- A chatbot back end that converts natural-language questions into structured API calls using an LLM with function/tool calling.
- A lightweight web chat UI that renders answers as text plus inline tables and charts.
- A defined, demonstrable set of supported question types (see Section 7).

### 3.2 Out of Scope (Prototype)
- Live connection to a real Clarity/Planview instance (mock APIs simulate them; adapter pattern keeps a real swap easy).
- Authentication/authorization beyond a simple API key stub.
- Write operations (the chatbot is read-only for this phase).
- The proactive monitoring agent (Concept 2 — separate BRD, later phase).

### 3.3 Domain Scope
Phase 1 covers **Demand Management** only — the "Idea" object and its financials, health, issues, risks, and audit history. The architecture must allow additional domains (Projects, Resources) to be added later without redesign.

---

## 4. Personas

| Persona | Need |
|---|---|
| **PMO Analyst** | Quickly pull lists of ideas by status/health/budget without building reports. |
| **Portfolio Manager** | Ask portfolio-level questions ("total approved budget for active ideas") and see trends. |
| **Demand/Idea Owner** | Check the current state and change history of their own idea. |
| **Executive** | Ask plain-English questions in a meeting and get an instant, credible answer. |

---

## 5. Solution Overview

```
User (NL question)
   │
   ▼
Chat UI (vanilla JS / HTML / CSS)
   │  POST /api/chat
   ▼
Chatbot Orchestrator (FastAPI)
   │  1. LLM intent parsing (function/tool calling)
   │  2. Map intent -> API call(s)
   ▼
PPM API Adapter ──► Demo API #1: Demand Details  (GET /api/ideas ...)
                └──► Demo API #2: Audit History   (GET /api/ideas/{id}/audit)
   │
   ▼  3. LLM formats results into a natural answer + chart/table spec
Chat UI renders answer + inline table/chart
```

The **adapter** is the key abstraction: the orchestrator never calls the PPM tool directly. It calls an adapter interface (`get_ideas`, `get_idea`, `get_audit`) whose mock implementation is used for the demo and can later be replaced with a Clarity/Planview implementation.

---

## 6. Demo API Specifications

Both APIs are mock REST services (FastAPI). Data is seeded from in-memory fixtures or a local JSON/SQLite store. All responses are JSON. Base path: `/api`.

### 6.1 Demo API #1 — Demand (Idea) Details API

**Data model — `Idea`**

| Field | Type | Notes |
|---|---|---|
| `idea_id` | string | e.g., `IDEA-1001` |
| `name` | string | Idea name |
| `status` | enum | `Draft`, `Submitted`, `Approved`, `On Hold`, `Rejected`, `Converted` |
| `business_unit` | string | e.g., `Finance`, `Supply Chain` |
| `owner` | string | Idea owner name |
| `annual_approved_budget` | number | Annual approved budget (USD) |
| `quarterly_estimates` | object | `{ "Q1": num, "Q2": num, "Q3": num, "Q4": num }` (cost estimates) |
| `health` | enum | Overall RAG: `Green`, `Amber`, `Red` |
| `issues` | array | List of `{ "id", "description", "severity", "status" }` |
| `risks` | array | List of `{ "id", "description", "probability", "impact", "status" }` |
| `created_date` | date | ISO 8601 |
| `last_updated` | date | ISO 8601 |

**Derived/computed helper field (returned by API):**
- `total_quarterly_estimate` = sum(Q1..Q4)
- `budget_variance` = `annual_approved_budget` − `total_quarterly_estimate` (negative = over budget)

**Endpoints**

| Method | Path | Description | Query params |
|---|---|---|---|
| GET | `/api/ideas` | List ideas, with optional filters | `status`, `health`, `business_unit`, `owner`, `over_budget` (bool), `min_budget`, `max_budget` |
| GET | `/api/ideas/{idea_id}` | Full detail of one idea | — |
| GET | `/api/ideas/summary` | Portfolio aggregates | `group_by` = `status` \| `health` \| `business_unit` |

**Sample response — `GET /api/ideas/IDEA-1001`**
```json
{
  "idea_id": "IDEA-1001",
  "name": "Customer Self-Service Portal",
  "status": "Approved",
  "business_unit": "Customer Experience",
  "owner": "Priya Nair",
  "annual_approved_budget": 1200000,
  "quarterly_estimates": { "Q1": 250000, "Q2": 400000, "Q3": 450000, "Q4": 300000 },
  "total_quarterly_estimate": 1400000,
  "budget_variance": -200000,
  "health": "Red",
  "issues": [
    { "id": "ISS-01", "description": "Vendor onboarding delayed", "severity": "High", "status": "Open" }
  ],
  "risks": [
    { "id": "RSK-01", "description": "Scope creep on integration", "probability": "Medium", "impact": "High", "status": "Open" }
  ],
  "created_date": "2026-01-15",
  "last_updated": "2026-06-20"
}
```

**Seed data — minimum 8 ideas** spanning all statuses and health values, including at least:
- 2 ideas **over budget** (negative variance) — for the "over budget" demo query.
- 2 **Red** health ideas with open issues/risks.
- A spread across at least 3 business units.
- A range of budgets ($150K–$3M) for min/max filtering.

### 6.2 Demo API #2 — Audit History API

**Data model — `AuditEntry`**

| Field | Type | Notes |
|---|---|---|
| `audit_id` | string | e.g., `AUD-5001` |
| `idea_id` | string | FK to Idea |
| `field` | string | Field that changed, e.g., `status`, `annual_approved_budget`, `quarterly_estimates.Q3`, `health` |
| `old_value` | string/number | Previous value |
| `new_value` | string/number | New value |
| `changed_by` | string | User who made the change |
| `changed_date` | datetime | ISO 8601 timestamp |
| `comment` | string | Optional change note |

**Endpoints**

| Method | Path | Description | Query params |
|---|---|---|---|
| GET | `/api/ideas/{idea_id}/audit` | Change history for one idea, newest first | `field` (filter), `from`, `to` (date range) |
| GET | `/api/audit` | Cross-idea audit query | `idea_id`, `field`, `changed_by`, `from`, `to` |

**Sample response — `GET /api/ideas/IDEA-1001/audit`**
```json
[
  {
    "audit_id": "AUD-5003",
    "idea_id": "IDEA-1001",
    "field": "health",
    "old_value": "Amber",
    "new_value": "Red",
    "changed_by": "Priya Nair",
    "changed_date": "2026-06-20T10:12:00Z",
    "comment": "Vendor delay escalated"
  },
  {
    "audit_id": "AUD-5002",
    "idea_id": "IDEA-1001",
    "field": "quarterly_estimates.Q3",
    "old_value": 350000,
    "new_value": 450000,
    "changed_by": "Raj Mehta",
    "changed_date": "2026-05-02T14:30:00Z",
    "comment": "Re-estimated after design review"
  },
  {
    "audit_id": "AUD-5001",
    "idea_id": "IDEA-1001",
    "field": "status",
    "old_value": "Submitted",
    "new_value": "Approved",
    "changed_by": "Governance Board",
    "changed_date": "2026-02-01T09:00:00Z",
    "comment": "Approved in Q1 portfolio review"
  }
]
```

**Seed data:** at least 3–5 audit entries per idea for the 2–3 "hero" ideas used in the demo, covering changes to `status`, `health`, budget, and a quarterly estimate, so the "how did X change" story is rich.

---

## 7. Chatbot Functional Requirements

### 7.1 Core flow
1. User submits a natural-language message via the chat UI (`POST /api/chat`).
2. Orchestrator sends the message + tool/function schema to the LLM.
3. LLM returns a structured intent: which function to call and with what parameters (it does **not** invent data).
4. Orchestrator executes the corresponding adapter call(s) against the demo APIs.
5. Orchestrator passes the returned JSON back to the LLM to compose a concise natural-language answer, and emits a structured `render` block (table or chart) when appropriate.
6. UI displays the text answer plus any inline table/chart.

### 7.2 Function/Tool contract (LLM tool definitions)

The LLM is given these callable tools (names map 1:1 to adapter methods):

| Tool | Parameters | Maps to |
|---|---|---|
| `list_ideas` | `status?, health?, business_unit?, owner?, over_budget?, min_budget?, max_budget?` | `GET /api/ideas` |
| `get_idea` | `idea_id` | `GET /api/ideas/{idea_id}` |
| `summarize_ideas` | `group_by` | `GET /api/ideas/summary` |
| `get_audit_history` | `idea_id, field?, from?, to?` | `GET /api/ideas/{idea_id}/audit` |

The LLM must choose tools and parameters from the user's phrasing; unmatched questions return a graceful "I can answer questions about demand ideas, their budgets, health, issues/risks, and change history" fallback.

### 7.3 `/api/chat` contract

**Request**
```json
{ "message": "Which ideas are over budget?", "conversation_id": "abc-123" }
```

**Response**
```json
{
  "answer": "2 ideas are currently over budget: IDEA-1001 (Customer Self-Service Portal, -$200K) and IDEA-1004 (...).",
  "render": {
    "type": "table",
    "columns": ["Idea ID", "Name", "Approved Budget", "Est. Total", "Variance", "Health"],
    "rows": [ ["IDEA-1001", "Customer Self-Service Portal", 1200000, 1400000, -200000, "Red"], ... ]
  },
  "tools_used": ["list_ideas"],
  "conversation_id": "abc-123"
}
```
`render.type` may be `table`, `bar_chart`, `line_chart`, or `none`. Audit-over-time questions should prefer `line_chart` (value vs. `changed_date`).

### 7.4 Supported question catalogue (acceptance set)

The prototype must correctly answer at least these:

**Demand details**
- "What's the status of IDEA-1001?"
- "Show me all ideas that are over budget."
- "Which ideas have Red health?"
- "List approved ideas in the Finance business unit."
- "What's the total approved budget across all active ideas?"
- "Show Q3 estimates for all approved ideas."
- "Which ideas have open risks?"
- "What's the annual budget for the Customer Self-Service Portal?"

**Audit history**
- "How has the budget for IDEA-1001 changed over time?"
- "Who changed the health of IDEA-1001 and when?"
- "Show me all changes to IDEA-1001."
- "When was IDEA-1001 approved?"
- "What changed on IDEA-1001 in the last quarter?"

### 7.5 Conversation behaviour
- Maintain short conversation context so follow-ups work ("…and its risks?" after asking about an idea).
- Resolve idea names to IDs (e.g., "Customer Self-Service Portal" → `IDEA-1001`).
- Always be **grounded**: never fabricate field values; if the API returns nothing, say so.

---

## 8. Non-Functional Requirements

| Category | Requirement |
|---|---|
| **Performance** | Chat response < 3s for single-API queries (excluding LLM latency variability). |
| **Tool-agnostic** | All PPM access behind an adapter interface; mock vs. real swap requires no orchestrator change. |
| **Statelessness** | APIs are stateless; conversation context held by orchestrator keyed on `conversation_id`. |
| **Observability** | Log each turn: user message, chosen tool(s), parameters, latency. Useful for the demo narrative. |
| **Security (stub)** | Simple API-key header on the demo APIs; no PII in test data. |
| **Portability** | Runs locally with a single `docker compose up` or two terminal commands. |

---

## 9. Technical Architecture & Stack

| Layer | Technology | Notes |
|---|---|---|
| Demo APIs | **Python + FastAPI** | Two routers (`ideas`, `audit`); data from seed JSON or SQLite. |
| Chatbot orchestrator | **Python + FastAPI** | `/api/chat`; LLM client with function calling; adapter layer. |
| LLM | Any provider via API (configurable key) | Used for intent parsing + answer formatting only. |
| Adapter | Python interface `PPMAdapter` | `MockAdapter` for demo; `ClarityAdapter` stub for future. |
| Front end | **Vanilla JS + HTML + CSS** | Chat panel; renders tables and charts (lightweight chart lib via CDN, e.g., Chart.js). Tool-independent so it can be embedded as a plugin. |
| Packaging | Docker / docker-compose (optional) | One command to run all services. |

**Suggested repo structure**
```
ppm-nl-chatbot/
├── demo_apis/
│   ├── main.py            # FastAPI app, mounts routers
│   ├── routers/ideas.py
│   ├── routers/audit.py
│   ├── data/ideas.json
│   └── data/audit.json
├── orchestrator/
│   ├── main.py            # /api/chat
│   ├── llm.py             # tool/function calling
│   ├── tools.py           # tool schema definitions
│   └── adapters/
│       ├── base.py        # PPMAdapter interface
│       └── mock.py        # calls demo_apis
├── frontend/
│   ├── index.html
│   ├── app.js
│   └── styles.css
├── docker-compose.yml
└── README.md
```

---

## 10. Implementation Plan (phased, for Claude Code)

**Phase 1 — Demo APIs**
1. Scaffold FastAPI app with `ideas` and `audit` routers.
2. Create seed data (≥8 ideas, audit history for hero ideas) per Section 6.
3. Implement filtering, summary, and computed fields (`budget_variance`, `total_quarterly_estimate`).
4. Add OpenAPI docs + a few pytest cases.

**Phase 2 — Adapter + Orchestrator**
5. Define `PPMAdapter` interface and `MockAdapter` that calls the demo APIs.
6. Build `/api/chat` with LLM function-calling using the tool contract (Section 7.2).
7. Implement answer formatting + `render` block generation (table/chart selection logic).
8. Add conversation context keyed on `conversation_id` and name→ID resolution.

**Phase 3 — Front end**
9. Build the chat UI (message list, input, send).
10. Render `render.type` = table and charts (Chart.js via CDN).
11. Wire to `/api/chat`.

**Phase 4 — Demo polish**
12. Seed the "hero" narrative data so the acceptance questions (Section 7.4) all return compelling answers.
13. Add logging for the demo, a README with run instructions, and a scripted demo flow.

---

## 11. Acceptance Criteria

The prototype is accepted when:
1. Both demo APIs run and return the documented schemas, including computed fields and filters.
2. The chatbot correctly answers **all** questions in the Section 7.4 catalogue, calling the right tool with the right parameters.
3. "Over budget" and "Red health" queries return correct, grounded results rendered as a table.
4. At least one audit question ("how has the budget for IDEA-1001 changed?") renders a line chart of value over time.
5. Idea names resolve to IDs; follow-up questions use conversation context.
6. No fabricated data: every value in an answer traces to an API response.
7. The whole stack starts with documented commands and the front end talks to the back end end-to-end.

---

## 12. Demo Script (5–7 min, mixed audience)

1. **Hook (business):** "Getting this answer in Clarity takes 6 clicks across 3 screens. Watch this." 
2. Ask: *"Which ideas are over budget?"* → table appears.
3. Ask: *"Why is the Customer Self-Service Portal red?"* → issues/risks summarized.
4. Ask: *"How has its Q3 estimate changed over time?"* → line chart from audit history.
5. **Tech beat:** show the adapter layer / OpenAPI docs — "the chatbot is tool-agnostic; swap the adapter and it points at real Clarity or Planview."
6. **Close:** stats slide — 47% lack real-time KPIs, 50% spend a day+/month collating status; this removes that.

---

## 13. Future Extensions (post-hackathon)
- Real `ClarityAdapter` / `PlanviewAdapter` using their REST APIs.
- Additional domains: Projects, Resources, Financials.
- Write actions (update status, add risk) with approval guardrails.
- Embed as a native plugin/iframe inside the PPM tool.
- Link to **Concept 2** (proactive monitoring agent) so the same data layer powers both "ask" and "push."

---

## Appendix A — Reference Statistics (for pitch)
- 47% of teams lack access to real-time project KPIs.
- 50% spend a day or more per month manually collating status.
- Up to 60% of knowledge-worker time is "work about work."
- Only ~31% of projects fully succeed; average cost overrun ~27%.
