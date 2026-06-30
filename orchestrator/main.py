"""Orchestrator service — /api/chat plus the static chat UI.

Run standalone:  uvicorn orchestrator.main:app --port 8000
Then open:       http://localhost:8000/
"""
from __future__ import annotations

import logging
import uuid
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from .adapters.mock import MockAdapter
from .chat import Orchestrator
from .config import settings
from .llm.factory import build_llm_client

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
logger = logging.getLogger("orchestrator")

app = FastAPI(title="PPM NL Demand Chatbot — Orchestrator", version="1.0.0")
app.add_middleware(
    CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"]
)

_orchestrator: Optional[Orchestrator] = None


def get_orchestrator() -> Orchestrator:
    """Lazily build the orchestrator so the app boots even before a key is set."""
    global _orchestrator
    if _orchestrator is None:
        adapter = MockAdapter(settings.demo_api_base, settings.demo_api_key)
        llm = build_llm_client()  # raises clearly if the API key is missing
        _orchestrator = Orchestrator(llm, adapter)
        logger.info("Orchestrator ready: provider=%s model=%s", settings.llm_provider, llm.model)
    return _orchestrator


class ChatRequest(BaseModel):
    message: str
    conversation_id: Optional[str] = None


@app.post("/api/chat")
def chat(req: ChatRequest) -> dict:
    conversation_id = req.conversation_id or str(uuid.uuid4())
    try:
        orch = get_orchestrator()
    except Exception as exc:  # provider/key misconfiguration
        logger.exception("Failed to initialise orchestrator")
        raise HTTPException(status_code=503, detail=f"LLM not configured: {exc}")
    try:
        return orch.handle(req.message, conversation_id)
    except Exception as exc:
        logger.exception("chat failed")
        raise HTTPException(status_code=500, detail=str(exc))


@app.get("/api/health")
def health() -> dict:
    return {"status": "ok", "provider": settings.llm_provider}


# Serve the static chat UI at the root.
_frontend = Path(__file__).resolve().parent.parent / "frontend"
if _frontend.is_dir():
    app.mount("/", StaticFiles(directory=str(_frontend), html=True), name="frontend")
