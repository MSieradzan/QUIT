"""FastAPI app entry point (design.md §1/§3.7, plan.md decision 9).

Builds the ASGI app from `routes.py`'s router and nothing else — no write routes,
per `plan.md` line 133's "monitoring never calls into the trading engine". `run()` backs
this module's `quant-api` console script (`pyproject.toml`): a console-script entry must be
a callable, not an ASGI app object, so it wraps `uvicorn.run`.
"""

from __future__ import annotations

import os

from fastapi import FastAPI

from quant_monitoring.api.routes import router

app = FastAPI(title="quant-monitoring", description="Read-only monitoring API.")
app.include_router(router)


def run() -> None:
    import uvicorn

    uvicorn.run(
        "quant_monitoring.api.main:app",
        host=os.environ.get("QUANT_API_HOST", "127.0.0.1"),
        port=int(os.environ.get("QUANT_API_PORT", "8000")),
        reload=False,
    )


__all__ = ["app", "run"]
