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

from .adapters.base import PPMAdapter
from .adapters.factory import ADAPTER_NAMES, build_adapter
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
_adapters: dict[str, PPMAdapter] = {}
_active_adapter_name: str = settings.ppm_adapter


def _get_or_build_adapter(name: str) -> PPMAdapter:
    if name not in _adapters:
        _adapters[name] = build_adapter(name)
    return _adapters[name]


def get_orchestrator() -> Orchestrator:
    """Lazily build the orchestrator so the app boots even before a key is set."""
    global _orchestrator
    if _orchestrator is None:
        adapter = _get_or_build_adapter(_active_adapter_name)
        llm = build_llm_client()  # raises clearly if the API key is missing
        _orchestrator = Orchestrator(llm, adapter)
        logger.info(
            "Orchestrator ready: provider=%s model=%s adapter=%s",
            settings.llm_provider,
            llm.model,
            _active_adapter_name,
        )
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


class AdapterSwitchRequest(BaseModel):
    name: str


@app.get("/api/adapters")
def list_adapters() -> dict:
    return {"active": _active_adapter_name, "available": list(ADAPTER_NAMES)}


@app.post("/api/adapters")
def switch_adapter(req: AdapterSwitchRequest) -> dict:
    global _active_adapter_name
    name = req.name.lower()
    if name not in ADAPTER_NAMES:
        raise HTTPException(status_code=400, detail=f"Unknown adapter '{name}'. Use one of {ADAPTER_NAMES}.")
    try:
        adapter = _get_or_build_adapter(name)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Could not activate '{name}': {exc}")
    try:
        orch = get_orchestrator()
    except Exception as exc:
        raise HTTPException(status_code=503, detail=f"LLM not configured: {exc}")
    orch.set_adapter(adapter)
    _active_adapter_name = name
    logger.info("Switched active adapter to %s", name)
    return {"active": _active_adapter_name}


# Serve the static chat UI at the root.
_frontend = Path(__file__).resolve().parent.parent / "frontend"
if _frontend.is_dir():
    app.mount("/", StaticFiles(directory=str(_frontend), html=True), name="frontend")
