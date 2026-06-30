"""Demo APIs service — mounts the Ideas and Audit routers.

Run standalone:  uvicorn demo_apis.main:app --port 8001
OpenAPI docs at: http://localhost:8001/docs
"""
from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .routers import audit, ideas

app = FastAPI(
    title="PPM Demo APIs — Demand & Audit",
    description="Mock Clarity-style REST APIs for the NL Demand Management Chatbot.",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(ideas.router)
app.include_router(audit.router)


@app.get("/health", tags=["meta"])
def health() -> dict:
    return {"status": "ok"}
