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
from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

import copilot
import sandbox
from anomaly import SLA, AnomalyEngine
from telemetry import SCENARIOS, simulator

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

# Most recent enriched frame, updated by the WS loop — lets the copilot
# endpoint reason about current state without the client re-sending it.
latest_frame: dict | None = None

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


@app.get("/scenarios")
def list_scenarios():
    """Return the 4 injectable fault scenarios for the frontend selector."""
    return {
        sid: {"label": s["label"], "description": s["description"]}
        for sid, s in SCENARIOS.items()
    }


class ScenarioRequest(BaseModel):
    scenario: str = "congestion"
    duration_s: float = Field(default=120.0, ge=10.0, le=300.0)


@app.post("/trigger/scenario")
def trigger_scenario(req: ScenarioRequest = ScenarioRequest()):
    """
    Select and inject one of the 4 named fault scenarios — beat 2 of the
    demo flow. Duration defaults to 120s to cover the full demo timeline
    (council takes 1-2 min on CPU).
    """
    try:
        info = simulator.inject_scenario(req.scenario, req.duration_s)
        return {"triggered": True, **info}
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.post("/trigger/microburst")
def trigger_microburst(req: MicroburstRequest = MicroburstRequest()):
    """Inject a transient micro-burst using the currently active scenario."""
    info = simulator.inject_microburst(duration_s=req.duration_s)
    return {"triggered": True, **info}


@app.get("/copilot/status")
def copilot_status():
    """Confirms the local LLM is reachable and the model is pulled."""
    return {"model": copilot.MODEL, "available": copilot.is_ollama_available()}


@app.post("/copilot/analyze")
def copilot_analyze():
    """
    Stream the two-agent council's analysis of the current network state —
    beat 4 of the demo flow ("The AI Fix"). Plain text, streamed chunk by
    chunk, role-tagged for the React center panel.
    """
    frame = latest_frame
    if frame is None:
        # No WS client has connected yet — sample once so the demo still works.
        frame = simulator.sample()
        frame["analysis"] = engine.analyze(frame["metrics"], [frame["metrics"]], STREAM_INTERVAL_S)

    if not copilot.is_ollama_available():
        raise HTTPException(
            status_code=503,
            detail=f"Ollama model '{copilot.MODEL}' not available. "
                   f"Run: ollama pull {copilot.MODEL}",
        )

    return StreamingResponse(copilot.run_council(frame), media_type="text/plain")


@app.get("/sandbox/status")
def sandbox_status():
    """Confirms the Docker daemon is reachable for the digital twin."""
    return {"docker_available": sandbox.is_available()}


@app.post("/sandbox/validate")
def sandbox_validate():
    """
    Reproduce the current degradation on the digital twin, apply the fix,
    and confirm reachability is restored — beat 5 of the demo flow
    ("Digital Twin Confirmation").
    """
    frame = latest_frame
    if frame is None:
        frame = simulator.sample()

    if not sandbox.is_available():
        raise HTTPException(
            status_code=503,
            detail="Docker daemon not reachable. Start Docker Desktop and retry.",
        )

    report = sandbox.twin.validate_fix(frame["metrics"])
    return report


# ── WebSocket telemetry stream ───────────────────────────────────────────────
@app.websocket("/ws/telemetry")
async def telemetry_stream(ws: WebSocket):
    """
    Push one enriched frame every STREAM_INTERVAL_S seconds.

    Each frame is the Phase-1 telemetry plus an `analysis` block from the
    Phase-2 engine (anomaly verdict, contributing metrics, time-to-impact,
    severity). History is per-connection so each client gets a clean window.
    """
    global latest_frame
    await ws.accept()
    history: deque[dict] = deque(maxlen=HISTORY_WINDOW)
    try:
        while True:
            frame = simulator.sample()
            history.append(frame["metrics"])
            frame["analysis"] = engine.analyze(
                frame["metrics"], list(history), STREAM_INTERVAL_S
            )
            latest_frame = frame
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
