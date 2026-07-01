# Phase 5 Report — React NOC Dashboard

**Status:** ✅ Complete
**Date:** 2026-07-01

## Objective
Build the 3-panel dark-mode NOC dashboard as a real React app wired to the
live backend (Phases 1–4), replacing the static HTML prototype's fake data
with genuine backend responses.

## What was built

| File | Purpose |
|---|---|
| `frontend/package.json` | Vite + React 18 project config |
| `frontend/vite.config.js` | Dev server on port 5173 |
| `frontend/src/styles.css` | Full design system — JetBrains Mono, dark terminal aesthetic |
| `frontend/src/api.js` | WebSocket hook + fetch helpers for all backend endpoints |
| `frontend/src/councilParser.js` | Role-tag parser for streaming council text |
| `frontend/src/App.jsx` | State machine: steady→alert→council→twin→resolved |
| `frontend/src/components/TopBar.jsx` | Brand, clock, connection status |
| `frontend/src/components/LeftPane.jsx` | Live SLA countdown, real metrics, burst chart |
| `frontend/src/components/CenterPane.jsx` | Topology canvas, trigger buttons, agent council, twin log |
| `frontend/src/components/RightPane.jsx` | Risk card, fix text, deploy button |
| `frontend/src/components/BurstChart.jsx` | Canvas chart of real latency history |
| `frontend/src/components/TopologyCanvas.jsx` | Animated hub-branch link, state-aware color |
| `frontend/src/components/StatusBar.jsx` | Mode indicator |

## What's wired to real backend

| Dashboard element | Real data source |
|---|---|
| SLA countdown | `analysis.time_to_impact.seconds` from `/ws/telemetry` |
| Throughput / Packet Loss / Jitter / Interface Util | `metrics.*` from `/ws/telemetry` |
| Metric color (green/amber/red) | Compared against `/sla` config limits |
| Burst chart | Rolling 60-frame latency history from WS |
| Node status | `analysis.severity` from WS |
| Trigger button | `POST /trigger/microburst` (30s duration) |
| Traffic Analyst message | Streaming `POST /copilot/analyze` (real Llama-3 tokens) |
| Security Validator message | Same stream, parsed on `[SECURITY VALIDATOR]` tag |
| Risk card: severity/cause/sla | Derived from live `analysis` block |
| Risk card: consensus | Extracted from Security Validator's `VERDICT:` line |
| Recommended fix text | Extracted from LLM's `RECOMMENDED FIX:` / `FINAL RECOMMENDATION:` |
| Digital twin log | `POST /sandbox/validate` real before/after Docker reachability |
| Deploy button | Enabled only when twin verdict = PASS |

## What differs from the static prototype
| Static prototype | This build |
|---|---|
| 8-node fictional mesh topology | 2-node hub-branch matching real digital twin |
| Fake setTimeout data animations | Real WebSocket frames from anomaly engine |
| Hardcoded "2.84% packet loss" on trigger | Real degraded metrics from live simulator |
| LLM text scripted with fixed strings | Genuine Llama-3.1:8b streaming output |
| Fake `tc qdisc` / `batfish` log lines | Real Docker `ping` before/after measurements |
| RAG with fake SOP results | Honest placeholder (not yet wired) |

## Run instructions
```bash
# Terminal 1 — backend
cd backend && python -m uvicorn app:app --host 127.0.0.1 --port 8000

# Terminal 2 — frontend (requires Node.js v24+)
cd frontend && npm run dev
# Then open http://localhost:5173
```
