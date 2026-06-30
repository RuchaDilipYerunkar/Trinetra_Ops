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
from collections import deque
from pathlib import Path

import joblib
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from anomaly import SLA, AnomalyEngine
from telemetry import simulator

# How often a telemetry frame is pushed to connected clients.
STREAM_INTERVAL_S = 0.5

# Rolling window of recent metrics used for time-to-impact extrapolation.
HISTORY_WINDOW = 20

MODEL_PATH = Path(__file__).resolve().parent / "models_store" / "anomaly.joblib"


def _load_engine() -> AnomalyEngine:
    """Load the persisted anomaly engine, or fit one on the fly if missing."""
    if MODEL_PATH.exists():
        return joblib.load(MODEL_PATH)
    # Fallback: fit a fresh engine from baseline samples so the app still runs.
    from telemetry import TelemetrySimulator
    sim = TelemetrySimulator()
    baseline = [sim.sample()["metrics"] for _ in range(600)]
    return AnomalyEngine().fit(baseline)


engine = _load_engine()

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
    return {"status": "ok", "engine_fitted": engine.fitted}


@app.get("/sla")
def sla_config():
    """Expose SLA limits so the dashboard can draw threshold lines."""
    return SLA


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
    """
    Push one enriched frame every STREAM_INTERVAL_S seconds.

    Each frame is the Phase-1 telemetry plus an `analysis` block from the
    Phase-2 engine (anomaly verdict, contributing metrics, time-to-impact,
    severity). History is per-connection so each client gets a clean window.
    """
    await ws.accept()
    history: deque[dict] = deque(maxlen=HISTORY_WINDOW)
    try:
        while True:
            frame = simulator.sample()
            history.append(frame["metrics"])
            frame["analysis"] = engine.analyze(
                frame["metrics"], list(history), STREAM_INTERVAL_S
            )
            await ws.send_json(frame)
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
