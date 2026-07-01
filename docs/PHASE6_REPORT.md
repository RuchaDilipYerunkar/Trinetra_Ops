# Phase 6 Report — Integration & Demo Flow

**Status:** ✅ Complete
**Date:** 2026-07-01

## Objective
Wire the full 5-beat demo narrative end-to-end, add 4 distinct fault scenarios,
polish the council UX, and verify air-gap compliance across the complete pipeline.

## What was built / fixed

### 1. 4 Fault Scenarios (backend)
`backend/telemetry.py` — `SCENARIOS` dict with distinct metric profiles:

| ID | Label | Key signature |
|---|---|---|
| `congestion` | Progressive Congestion Buildup | Throughput collapse + packet loss |
| `bgp_flap` | BGP Route Flap Cascade | Jitter/latency spikes, moderate loss |
| `mpls_failure` | Intermittent MPLS Underlay Failure | Heavy packet loss + throughput collapse |
| `policy_drift` | Controller Misconfiguration / Policy Drift | Slow interface utilization creep (tests Prophet) |

`backend/app.py` — `GET /scenarios` (list) + `POST /trigger/scenario` (select & inject)

### 2. LLM context enriched with scenario metadata
`backend/copilot.py` — `build_context()` now includes `Fault scenario:` and
`Scenario description:` so Traffic Analyst and Security Validator reason about
the correct fault class rather than reasoning purely from metric deltas.

### 3. Demo duration fixed
`DEMO_DURATION_S = 120s` in `App.jsx` (was 30s) — ensures the simulated
fault persists long enough for the full council + twin validation cycle to
complete on CPU (Llama-3.1:8B takes ~1–2 min).

### 4. Council UX polished (frontend)
- Immediate "Contacting local LLM — generating analysis…" message on trigger
  (no more silent wait before first token arrives)
- `CenterPane.jsx` — agent message boxes auto-scroll as tokens stream in
- 4 scenario selector buttons added above the trigger bar

### 5. Air-gap compliance check
`tests/test_airgap.py` — patches `socket.create_connection` and
`socket.getaddrinfo` to intercept any outbound call that isn't
`127.0.0.1`/`localhost`. Exercises full pipeline (all 4 scenarios).

**Result: 0 outbound connection attempts — PASS**

## 5-Beat Demo Flow (verified)

| Beat | What happens | Backend call |
|---|---|---|
| 1 Steady State | Dashboard green, real WS metrics streaming | `/ws/telemetry` |
| 2 Trigger | Select scenario → click "Trigger Incident Simulation" | `POST /trigger/scenario` |
| 3 Countdown | SLA timer from real time-to-impact prediction, metrics turn red | WS `analysis.time_to_impact` |
| 4 AI Fix | Traffic Analyst + Security Validator stream in real-time | `POST /copilot/analyze` |
| 5 Twin + Deploy | Real Docker sandbox validates fix → Deploy button unlocks → resolved | `POST /sandbox/validate` |

## Files changed
- `backend/telemetry.py` — 4 scenario profiles, `inject_scenario()` method
- `backend/app.py` — `/scenarios` + `/trigger/scenario` endpoints
- `backend/copilot.py` — scenario-aware LLM context
- `frontend/src/api.js` — `triggerScenario()`, `fetchScenarios()`
- `frontend/src/App.jsx` — 120s duration, scenario state, immediate council feedback
- `frontend/src/components/CenterPane.jsx` — scenario selector, auto-scroll
- `frontend/src/styles.css` — scenario button grid styles
- `tests/test_airgap.py` — air-gap compliance test (new)
