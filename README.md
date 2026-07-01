# PPM NL Demand Management Chatbot

A vendor-neutral, natural-language chatbot over Project & Portfolio Management
(PPM) **Demand Management** data. Ask questions like *"Which ideas are over
budget?"* or *"How has the budget for IDEA-1001 changed over time?"* and get a
grounded answer with an inline table or chart — instead of clicking through a
tool like Broadcom Clarity.

Built to the spec in [`BRD_NL_Demand_Chatbot.md`](./BRD_NL_Demand_Chatbot.md).

## Architecture

```
Browser chat UI (vanilla JS + Chart.js)
   │  POST /api/chat
   ▼
Orchestrator (FastAPI, :8000)
   │  1. LLM intent parsing (native tool calling)   ← provider-configurable
   │  2. Map tools → PPMAdapter calls
   │  3. Compose grounded answer + render block (table/chart)
   ▼
PPMAdapter  ──(MockAdapter, HTTP)──►  Demo APIs (FastAPI, :8001)
                                       • GET /api/ideas (+ filters, summary)
                                       • GET /api/ideas/{id}/audit
            ──(PlanviewAdapter, OData)►  Planview PPM OData feed
                                       • WorkDimension (or a tenant NSQL view)
```

The **adapter** is the key abstraction: the orchestrator never calls a PPM tool
directly. Swap `MockAdapter` for a `ClarityAdapter`/`PlanviewAdapter` and the
chatbot points at a real backend with no orchestrator change. The active
adapter is also switchable at **runtime** from the "Data source" dropdown in
the chat UI (`GET`/`POST /api/adapters`) — switching starts a fresh
conversation since a different backend can have a different idea roster.

The **LLM is provider-configurable** (`LLM_PROVIDER=anthropic|openai|ollama`);
the orchestrator runs a provider-neutral tool-calling loop. Default: Anthropic
Claude (`claude-opus-4-8`). Use `ollama` to run fully local/offline against a
tool-calling-capable model (e.g. `llama3.1`) served by `ollama serve` — no API
key required.

The **render block is built deterministically** from the API data (not by the
LLM), so every value in a table/chart traces back to an API response — nothing
is fabricated.

## Project layout

```
demo_apis/        FastAPI service — Demand (Idea) Details + Audit History APIs
  routers/        ideas.py, audit.py
  data/           ideas.json, audit.json  (seed data, 8 ideas + audit history)
  store.py        in-memory store, filters, computed fields
orchestrator/     FastAPI service — /api/chat + serves the UI
  llm/            base.py (neutral interface), anthropic_client.py, openai_client.py, ollama_client.py, factory.py
  adapters/       base.py (PPMAdapter), mock.py (demo APIs), planview.py (Planview OData), factory.py
  tools.py        tool/function contract (maps 1:1 to adapter methods)
  chat.py         orchestration loop, conversation context, name→ID roster
  render.py       deterministic table / bar_chart / line_chart builder
frontend/         index.html, app.js, styles.css
tests/            pytest — demo APIs + render logic
```

## Run it

### 1. Install

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
```

### 2. Configure the LLM key

```bash
cp .env.example .env
# edit .env and set ANTHROPIC_API_KEY=...   (or LLM_PROVIDER=openai + OPENAI_API_KEY)
```

### 3. Start both services

```bash
./run.sh        # demo APIs on :8001, orchestrator + UI on :8000
# ...
./stop.sh       # stop them
```

Then open **http://localhost:8000/** for the chat UI, and
**http://localhost:8001/docs** for the demo API OpenAPI page.

> Ports 8000/8001 must be free. If 8000 is taken, run the orchestrator on
> another port: `uvicorn orchestrator.main:app --port 8010` (and the demo APIs
> with `uvicorn demo_apis.main:app --port 8001`).

### Or with Docker

```bash
ANTHROPIC_API_KEY=sk-... docker compose up --build
```

### Run the tests

```bash
pytest          # demo API schemas/filters/summary/audit + render logic
```

## Example questions

**Demand details** — *Which ideas are over budget?* · *Which ideas have Red
health?* · *List approved ideas in the Finance business unit.* · *What's the
total approved budget across all active ideas?* · *What's the annual budget for
the Customer Self-Service Portal?*

**Audit history** — *How has the budget for IDEA-1001 changed over time?*
(line chart) · *Who changed the health of IDEA-1001 and when?* · *Show me all
changes to IDEA-1001.* · *When was IDEA-1001 approved?*

## Demo script (≈5 min)

1. *"Which ideas are over budget?"* → table appears (IDEA-1001, IDEA-1004).
2. *"Why is the Customer Self-Service Portal red?"* → issues/risks summarized.
3. *"How has its Q3 estimate changed over time?"* → line chart from audit history.
4. Show the adapter layer / the OpenAPI page at `:8001/docs` — *"the chatbot is
   tool-agnostic; swap the adapter and it points at real Clarity or Planview."*

## Configuration reference

| Env var | Default | Purpose |
|---|---|---|
| `LLM_PROVIDER` | `anthropic` | `anthropic`, `openai`, or `ollama` |
| `ANTHROPIC_API_KEY` | — | required for the default provider |
| `OPENAI_API_KEY` | — | required when `LLM_PROVIDER=openai` |
| `OLLAMA_BASE_URL` | `http://localhost:11434` | Ollama server address, used when `LLM_PROVIDER=ollama` |
| `LLM_MODEL` | `claude-opus-4-8` / `gpt-4o` / `llama3.1` | override the model |
| `DEMO_API_BASE` | `http://localhost:8001` | where the adapter reaches the demo APIs |
| `DEMO_API_KEY` | — | if set, demo APIs require an `X-API-Key` header |
| `MAX_TOOL_ROUNDS` | `4` | cap on tool-calling rounds per chat turn |
| `PPM_ADAPTER` | `mock` | `mock` or `planview`; also switchable at runtime in the UI |
| `PLANVIEW_ODATA_BASE` | — | Planview OData feed, e.g. `https://<account>.pvcloud.com/odataservice/odataservice.svc` |
| `PLANVIEW_USERNAME` / `PLANVIEW_PASSWORD` | — | Basic auth; username is `<server>\<username>` |
| `PLANVIEW_ODATA_ENTITY` | `WorkDimension` | OData view backing `list_ideas`/`get_idea` |
| `PLANVIEW_ODATA_AUDIT_ENTITY` | — | OData view backing `get_audit_history` (no default — must be authored per tenant) |
| `PLANVIEW_FIELD_*` | see `.env.example` | maps our Idea fields to your OData view's property names |

> Note: not all Ollama models support native tool calling. Use a model that
> does (e.g. `llama3.1`, `qwen2.5`, `mistral-nemo`) — otherwise the chatbot
> can't invoke the Demand Management tools.

## Planview adapter — verified behavior & known gaps

`PlanviewAdapter` (`orchestrator/adapters/planview.py`) talks to Planview's
OData v3 feed rather than the SOAP `iQueryService`. Verified against a live
sandbox tenant:

- Basic auth username is `<server>\<username>` (not `<database>\<username>`
  as some Planview docs show).
- `$filter`/`$select`/`$format=json` work as standard OData v3.
- Key-based addressing (`WorkDimension(1)`) 404s on NSQL-backed views — use
  `$filter=<id field> eq '<value>'` for single-record lookups instead (what
  `get_idea` does).

Known gaps, left as documented follow-up rather than guessed at:

- The stock `WorkDimension` view has no budget/quarterly-estimate/business-unit
  fields — a real deployment needs a tenant-authored NSQL/OData view with
  those columns, pointed at via `PLANVIEW_ODATA_ENTITY` + `PLANVIEW_FIELD_*`.
- `get_audit_history` requires `PLANVIEW_ODATA_AUDIT_ENTITY`; Planview has no
  generic audit-trail OData view, so one must be authored per tenant.
- The REST `public-api/v1` (OAuth2 client-credentials, `/project/{id}`) is
  **not implemented** — it couldn't be validated in testing (no client
  credentials, Swagger unreachable at the documented paths). The OData path
  above satisfies the full `PPMAdapter` interface on its own; add REST
  enrichment behind the same interface once a tenant's REST access is confirmed.
