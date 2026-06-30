"""
Trinetra Ops backend — Phase 1.

FastAPI application exposing:
  GET  /health                     liveness probe
  GET  /                           service banner
  POST /trigger/microburst         inject a transient anomaly
  WS   /ws/telemetry               live telemetry stream (the heartbeat)

This is the contract every other phase builds against. The WebSocket pushes one
JSON telemetry frame every STREAM_INTERVAL_S seconds (see telemetry.sample()).

Air-gap note: binds to localhost only; makes zero outbound calls.
"""

from __future__ import annotations

import asyncio
import contextlib

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from telemetry import simulator

# How often a telemetry frame is pushed to connected clients.
STREAM_INTERVAL_S = 0.5

app = FastAPI(
    title="Trinetra Ops — Backend",
    description="Air-gapped predictive NOC copilot (Topic 13) — Phase 1 heartbeat",
    version="0.1.0",
)

# Allow the React dev server (Phase 5) to connect during local development.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_methods=["*"],
    allow_headers=["*"],
)


# ── REST endpoints ──────────────────────────────────────────────────────────
@app.get("/")
def banner():
    return {
        "service": "trinetra-ops-backend",
        "phase": 1,
        "stream": "/ws/telemetry",
        "interval_s": STREAM_INTERVAL_S,
    }


@app.get("/health")
def health():
    return {"status": "ok"}


class MicroburstRequest(BaseModel):
    duration_s: float = Field(default=6.0, ge=0.5, le=60.0,
                              description="How long the micro-burst lasts.")


@app.post("/trigger/microburst")
def trigger_microburst(req: MicroburstRequest = MicroburstRequest()):
    """Inject a transient micro-burst — beat 2 of the demo flow."""
    info = simulator.inject_microburst(duration_s=req.duration_s)
    return {"triggered": True, **info}


# ── WebSocket telemetry stream ───────────────────────────────────────────────
@app.websocket("/ws/telemetry")
async def telemetry_stream(ws: WebSocket):
    """Push one telemetry frame every STREAM_INTERVAL_S seconds."""
    await ws.accept()
    try:
        while True:
            await ws.send_json(simulator.sample())
            await asyncio.sleep(STREAM_INTERVAL_S)
    except WebSocketDisconnect:
        pass
    except Exception:
        with contextlib.suppress(Exception):
            await ws.close()


if __name__ == "__main__":
    import uvicorn

    # localhost-only bind reinforces the air-gap posture.
    uvicorn.run("app:app", host="127.0.0.1", port=8000, reload=True)
