# Phase 1 Report — Backend Foundation

**Status:** ✅ Complete
**Date:** 2026-06-30

## Objective
Build the backend heartbeat: a FastAPI service that streams mock network telemetry
over a WebSocket and supports injecting a transient micro-burst anomaly. This is the
contract every later phase plugs into.

## What was built

| File | Purpose |
|---|---|
| `backend/telemetry.py` | `TelemetrySimulator` — realistic metrics with injectable micro-burst |
| `backend/app.py` | FastAPI app: WebSocket stream + trigger + health endpoints |
| `backend/__init__.py` | package marker |
| `tests/test_telemetry.py` | unit tests for simulator behaviour |
| `tests/smoke_ws.py` | live end-to-end WebSocket + trigger test |

## API contract (consumed by Phases 2 & 5)

| Endpoint | Method | Purpose |
|---|---|---|
| `/ws/telemetry` | WS | one JSON frame every 0.5s |
| `/trigger/microburst` | POST | inject a burst (demo beat 2); body `{"duration_s": 6.0}` |
| `/health` | GET | liveness probe |
| `/` | GET | service banner |

### Telemetry frame schema
```json
{
  "timestamp": "2026-06-30T16:51:08Z",
  "tick": 42,
  "node": "HUB-01",
  "state": "normal | microburst",
  "burst_intensity": 0.0,
  "metrics": {
    "latency_ms": 12.0,
    "jitter_ms": 1.0,
    "packet_loss_pct": 0.05,
    "throughput_mbps": 850.0,
    "interface_util_pct": 45.0
  }
}
```

## Verification

- **Unit tests** (`test_telemetry.py`): sample contract, normal metrics stay within
  ~15% of baseline, micro-burst spikes then recovers — **all passing**.
- **Live smoke test** (`smoke_ws.py`): observed normal → trigger → burst transition.
  Sample burst frame: latency 12→56 ms, packet loss 0.05→0.67 %, throughput
  831→509 Mbps, state flipped to `microburst`. **Passed.**

## Air-gap posture
Server binds to `127.0.0.1` only; no outbound calls. CORS limited to the local React
dev origin (`localhost:5173`).

## What Phase 2 consumes
Phase 2 (predictive engine) subscribes to `/ws/telemetry`, runs Scikit-Learn anomaly
detection on the `metrics` block, and computes time-to-impact — emitting anomaly
events alongside the stream.

## Run instructions
```bash
cd backend
python -m uvicorn app:app --host 127.0.0.1 --port 8000 --reload
# trigger a burst:
curl -X POST http://127.0.0.1:8000/trigger/microburst -H "Content-Type: application/json" -d "{\"duration_s\":6}"
```
