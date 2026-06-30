"""Simple API-key header stub (NFR: Security stub).

The demo APIs accept any request when no key is configured, so the prototype
runs with zero setup. If ``DEMO_API_KEY`` is set in the environment, requests
must send a matching ``X-API-Key`` header.
"""
from __future__ import annotations

import os

from fastapi import Header, HTTPException, status

_EXPECTED = os.getenv("DEMO_API_KEY")


async def require_api_key(x_api_key: str | None = Header(default=None)) -> None:
    if _EXPECTED is None:
        return
    if x_api_key != _EXPECTED:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or missing X-API-Key",
        )
