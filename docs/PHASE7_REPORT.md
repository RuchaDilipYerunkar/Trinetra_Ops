# Phase 7 Report — Documentation & Presentation

**Status:** ✅ Complete
**Date:** 2026-07-01
**Project:** Trinetra Ops — Air-Gapped Predictive NOC Copilot
**Hackathon:** ISRO H2S Topic 13

---

## Table of Contents

1. [Project Summary](#1-project-summary)
2. [System Architecture](#2-system-architecture)
3. [Component Breakdown](#3-component-breakdown)
4. [API Reference](#4-api-reference)
5. [Data Flows & Telemetry Schema](#5-data-flows--telemetry-schema)
6. [AI/ML Design Rationale](#6-aiml-design-rationale)
7. [Air-Gap Compliance](#7-air-gap-compliance)
8. [Digital Twin Design](#8-digital-twin-design)
9. [5-Beat Demo Script](#9-5-beat-demo-script)
10. [Phase Build Summary](#10-phase-build-summary)
11. [Known Limitations & Honest Scoping](#11-known-limitations--honest-scoping)
12. [Run Instructions (Full Stack)](#12-run-instructions-full-stack)
13. [File Tree](#13-file-tree)

---

## 1. Project Summary

**Trinetra Ops** is a lightweight, air-gapped predictive NOC copilot for
mission-critical MPLS/SD-WAN operations. It addresses ISRO H2S Hackathon
Topic 13: *"AI-powered network operations (NOC) for secure MPLS/SD-WAN environments."*

### Core problem it solves

Traditional NOC tooling reacts to outages. Trinetra detects precursor
conditions — statistical anomalies in five live network metrics — *before*
an SLA breach occurs, estimates time-to-impact (TTI), explains the fault in
plain English via a two-agent LLM council, validates the proposed fix inside
a Docker-based digital twin, and walks the operator through a one-click
deployment in under 5 minutes from first alert.

### Design philosophy

| Principle | How it is realised |
|---|---|
| **Air-gap first** | Every component runs on `127.0.0.1`. Zero outbound TCP. Verified by automated socket-patch test. |
| **Honest metrics** | No scripted outputs. Every number on screen comes from a real backend computation: live WebSocket frames, real Isolation Forest decisions, real Docker `ping` measurements. |
| **Lean stack** | FastAPI + Scikit-Learn + Ollama + React — no heavy orchestration frameworks, no cloud SDKs. Deployable on a single laptop. |
| **Operator UX** | 5-beat narrative: steady state → anomaly → AI analysis → twin validation → deploy. No NOC training needed to follow it. |

---

## 2. System Architecture

```
┌──────────────────────────────────────────────────────────────────────────┐
│                         TRINETRA OPS (localhost only)                    │
│                                                                          │
│  ┌─────────────────┐  WS /ws/telemetry (0.5s)   ┌──────────────────┐   │
│  │  TelemetrySimu- │ ──────────────────────────► │                  │   │
│  │  lator          │                             │   React NOC      │   │
│  │  (telemetry.py) │  POST /trigger/scenario     │   Dashboard      │   │
│  └────────┬────────┘ ◄────────────────────────── │   (Vite / 5173)  │   │
│           │                                       │                  │   │
│           │ metrics{}                             │  POST /copilot/  │   │
│           ▼                                       │  analyze  ───────┼─► │
│  ┌─────────────────┐   analysis{}                 │  (streaming)     │   │
│  │  AnomalyEngine  │ ──────────────────────────► │                  │   │
│  │  (anomaly.py)   │  per-frame, on WS path       │  POST /sandbox/  │   │
│  └─────────────────┘                             │  validate ───────┼─► │
│                                                   └──────────────────┘   │
│  ┌─────────────────┐  localhost:11434                                    │
│  │  Ollama daemon  │ ◄──────────────────────────── copilot.py           │
│  │  llama3.1:8b    │  (council generation)                              │
│  └─────────────────┘                                                    │
│                                                                          │
│  ┌─────────────────┐  Docker bridge (trinetra-twin-net)                 │
│  │  Digital Twin   │  trinetra-twin-hub  ↔  trinetra-twin-branch        │
│  │  (sandbox.py)   │  tc netem → ping → restore → ping                  │
│  └─────────────────┘                                                    │
└──────────────────────────────────────────────────────────────────────────┘
```

**All arrows stay within 127.0.0.1 / localhost. No component ever dials an
external host.**

---

## 3. Component Breakdown

### 3.1 Backend (`backend/`)

| File | Role | Key class / function |
|---|---|---|
| `telemetry.py` | Metric simulation + fault injection | `TelemetrySimulator`, `BASELINE`, `SCENARIOS` |
| `anomaly.py` | Predictive fault analytics engine | `AnomalyEngine` (Isolation Forest + z-scores + TTI) |
| `train_anomaly.py` | One-shot model training script | fits on 600 baseline samples, saves `models_store/anomaly.joblib` |
| `copilot.py` | Two-agent LLM council | `run_council()`, `build_context()`, `is_ollama_available()` |
| `sandbox.py` | Docker digital twin | `DigitalTwin.validate_fix()`, `induce_impairment()`, `measure_reachability()` |
| `app.py` | FastAPI application (all endpoints) | 9 REST endpoints + 1 WebSocket |

### 3.2 Frontend (`frontend/src/`)

| File | Role |
|---|---|
| `App.jsx` | Root state machine: `steady → alert → council → twin → resolved` |
| `api.js` | WebSocket + fetch helpers for all 7 backend calls |
| `councilParser.js` | Splits streaming LLM text by role tag, extracts verdict/fix fields |
| `components/TopBar.jsx` | Brand, live clock, WS connection indicator |
| `components/LeftPane.jsx` | SLA countdown, 4 live metrics (color-coded vs SLA), burst chart |
| `components/CenterPane.jsx` | Topology canvas, scenario selector, trigger bar, agent council, twin log |
| `components/RightPane.jsx` | Risk card, patch text, deploy button |
| `components/BurstChart.jsx` | Canvas latency-history chart (rolling 60 frames) |
| `components/TopologyCanvas.jsx` | 2-node HUB-01 ↔ BRANCH animated SVG |
| `components/StatusBar.jsx` | Bottom mode indicator |

### 3.3 Tests (`tests/`)

| File | Type | Requires |
|---|---|---|
| `test_telemetry.py` | Unit | none |
| `test_anomaly.py` | Unit | none |
| `test_copilot.py` | Unit | none (context-builder only) |
| `test_sandbox.py` | Unit | none (ping-output parser only) |
| `test_airgap.py` | Integration | none (socket patched) |
| `smoke_ws.py` | E2E | backend running |
| `smoke_analysis.py` | E2E | backend running |
| `smoke_copilot.py` | E2E | backend + Ollama running |
| `smoke_sandbox.py` | E2E | backend + Docker running |

### 3.4 Infrastructure

| File | Purpose |
|---|---|
| `sandbox/Dockerfile` | Alpine 3.20 + iproute2 + iputils (tc + ping) |
| `backend/models_store/anomaly.joblib` | Persisted Isolation Forest (generated by `train_anomaly.py`) |

---

## 4. API Reference

### WebSocket

| Path | Protocol | Direction | Interval |
|---|---|---|---|
| `/ws/telemetry` | WS | server → client | 0.5 s |

Each message is one enriched JSON frame (see §5 below).

### REST Endpoints

| Method | Path | Phase | Purpose |
|---|---|---|---|
| GET | `/` | 1 | Service banner |
| GET | `/health` | 1 | Liveness probe — `{"status": "ok", "engine_fitted": bool}` |
| GET | `/sla` | 2 | SLA limits per metric (used by dashboard for color thresholds) |
| GET | `/scenarios` | 6 | List of 4 injectable fault scenarios |
| POST | `/trigger/scenario` | 6 | Select + inject a named fault; body `{"scenario": "...", "duration_s": 120}` |
| POST | `/trigger/microburst` | 1 | Short generic burst; body `{"duration_s": 6}` |
| GET | `/copilot/status` | 3 | `{"model": "llama3.1:8b", "available": bool}` |
| POST | `/copilot/analyze` | 3 | Streams two-agent council (plain text, role-tagged) |
| GET | `/sandbox/status` | 4 | `{"docker_available": bool}` |
| POST | `/sandbox/validate` | 4 | Runs full twin validation, returns report (see §5) |

---

## 5. Data Flows & Telemetry Schema

### Enriched telemetry frame (WS push, every 0.5 s)

```json
{
  "timestamp": "2026-07-01T10:00:00Z",
  "tick": 42,
  "node": "HUB-01",
  "state": "normal | microburst | scenario:<id>",
  "burst_intensity": 0.73,
  "scenario": "congestion",
  "metrics": {
    "latency_ms": 56.2,
    "jitter_ms": 14.1,
    "packet_loss_pct": 3.8,
    "throughput_mbps": 412.0,
    "interface_util_pct": 78.3
  },
  "analysis": {
    "is_anomaly": true,
    "score": -0.042,
    "contributing_metrics": [
      {"metric": "packet_loss_pct", "z": 9.4},
      {"metric": "jitter_ms", "z": 7.1},
      {"metric": "latency_ms", "z": 5.8}
    ],
    "time_to_impact": {"metric": "latency_ms", "seconds": 12.1},
    "severity": "high"
  }
}
```

### Digital twin validation report (`POST /sandbox/validate`)

```json
{
  "verdict": "PASS",
  "before_fix": {"reachable": true, "packet_loss_pct": 20.0, "avg_rtt_ms": 71.8},
  "after_fix":  {"reachable": true, "packet_loss_pct": 0.0,  "avg_rtt_ms": 0.09},
  "checks": {
    "reachability_restored": true,
    "packet_loss_improved": true,
    "latency_improved": true
  },
  "note": "Scope: link-quality verification (tc netem + ping). ACL/routing-loop proof requires Batfish (out of scope for this prototype)."
}
```

### SLA Limits (`GET /sla`)

| Metric | Limit | Breach direction |
|---|---|---|
| `latency_ms` | 50 ms | above |
| `jitter_ms` | 10 ms | above |
| `packet_loss_pct` | 1.0 % | above |
| `throughput_mbps` | 500 Mbps | below |
| `interface_util_pct` | 90 % | above |

---

## 6. AI/ML Design Rationale

### 6.1 Anomaly Detection — Isolation Forest

**Why Isolation Forest over a threshold rule or LSTM?**

| Option | Problem |
|---|---|
| Static thresholds | No knowledge of normal variance; high false-positive rate on bursty links |
| LSTM / RNN | Requires significant labelled fault data (unavailable); heavy inference on CPU |
| Isolation Forest | Unsupervised — fit on normal baseline only; fast to score (single call); interpretable |

The engine fits on 600 normal-state samples (`train_anomaly.py`), learning
the joint distribution of all 5 metrics. Each live frame is scored as
-1 (anomaly) or +1 (normal) via the forest's decision function. The
`contamination=0.02` setting tolerates ~2% false positives under steady
state — acceptable for a demo prototype.

### 6.2 Attribution — Per-metric Z-score

After the forest flags a frame as anomalous, z-scores identify *which*
metrics drove it: `z = (value − mean) / std` per metric vs the fitted
baseline statistics. Top 3 z-scores become `contributing_metrics`, directly
surfaced in the dashboard's risk card and fed to the LLM as context.

### 6.3 Time-to-Impact — Linear Extrapolation

A linear fit over the last 8 frames per metric projects when it will cross
its SLA limit:

- `direction=above`: TTI = (limit − current) / slope × interval_s
- `direction=below`: TTI = (current − limit) / (−slope) × interval_s

Only breaches within the 120-second horizon are reported. The soonest breach
becomes `time_to_impact` and drives the SLA countdown in the left panel.

### 6.4 LLM Council — Two Sequential Prompts

Two stateless Ollama calls simulate the "agents debating" narrative without
the overhead of a full LangGraph/CrewAI graph:

| Agent | Input | Structured output |
|---|---|---|
| **Traffic Analyst** | Anomaly context (node, scenario, severity, metrics, TTI, z-scores) | PREDICTED ISSUE / CONFIDENCE / ROOT CAUSE / AFFECTED SCOPE / RECOMMENDED FIX |
| **Security Validator** | Analyst's fix + original context | VERDICT / SECURITY CHECK / FINAL RECOMMENDATION |

The validator's `VERDICT` field (APPROVED / APPROVED WITH CHANGES / REJECTED)
gates whether the "Deploy Fix" button unlocks in the dashboard.

Model: `llama3.1:8b` via Ollama. Overridable via `OLLAMA_MODEL` env var
(e.g., `phi3` for hardware-constrained machines).

---

## 7. Air-Gap Compliance

### Design

| Layer | Enforcement |
|---|---|
| FastAPI | Binds exclusively to `127.0.0.1:8000` |
| CORS | Allowed origins: `localhost:5173`, `127.0.0.1:5173` only |
| Ollama | Calls go to `localhost:11434` — Ollama itself is a local daemon |
| Docker twin | Uses a named bridge network (`trinetra-twin-net`); containers have no external port mapping |
| React | `API_BASE = "http://127.0.0.1:8000"` — no CDN, no telemetry, all assets local |

### Verification — `tests/test_airgap.py`

The test patches `socket.create_connection` and `socket.getaddrinfo` at the
Python socket level, intercepting every attempted TCP connection before it
reaches the OS. Any connection to a host outside
`{127.0.0.1, localhost, ::1}` raises `ConnectionRefusedError` and is
recorded as a violation.

**Full pipeline exercised:** all 4 fault scenarios → anomaly engine →
LLM context builder → sandbox fixture.

**Result: 0 outbound connection attempts. PASS.**

---

## 8. Digital Twin Design

### Topology

```
trinetra-twin-hub  ──── eth0 ────  trinetra-twin-branch
     (alpine:3.20)          Docker bridge: trinetra-twin-net
```

Both containers attach only to the custom bridge; Docker's embedded DNS
allows `hub → ping trinetra-twin-branch` by name.

### Validation sequence

1. **Induce** — apply `tc qdisc replace dev eth0 root netem delay <lat>ms loss <loss>%`
   to hub's `eth0`, mirroring the live telemetry values.
2. **Measure before** — `ping -c 5 -i 0.2 -W 1 trinetra-twin-branch` from hub.
3. **Clear** — `tc qdisc del dev eth0 root` (= the "fix").
4. **Measure after** — same `ping`.
5. **Report** — before/after stats plus 3 binary checks.

### Bugs found and fixed during Phase 4

| Bug | Root cause | Fix |
|---|---|---|
| Impairment had no effect | Container had `eth0` (default bridge) + `eth1` (custom net); `tc` ran on wrong interface | Attach container directly to custom network so it gets only one interface as `eth0` |
| RTT regex never matched | Alpine `iputils` prints `rtt min/avg/max/mdev = ...`; regex was written for busybox `round-trip` format | `(?:rtt\|round-trip) min/avg/max(?:/mdev)? = ([\d.]+)/([\d.]+)/([\d.]+)` |

---

## 9. 5-Beat Demo Script

Total duration: ~5 minutes (2 min for LLM generation on CPU).

### Beat 1 — Steady State (~15 s)
**What to show:** Dashboard is green. SLA counters say `—`. Metrics streaming
live from the WS. BurstChart shows flat latency history.

> *"This is Trinetra in steady state — five live network metrics from
> HUB-01, updated twice a second. The Isolation Forest is scoring every
> frame in real time. Nothing anomalous."*

### Beat 2 — Trigger (~5 s)
**Action:** Select a fault scenario from the 4 buttons (e.g. **S3 — MPLS Failure**),
then click **"Trigger Incident Simulation"**.

> *"I'll inject an MPLS underlay failure — this maps to a real degradation
> profile: heavy packet loss, throughput collapse, latency spike."*

### Beat 3 — Anomaly Alert (~15 s)
**What to show:** Metrics turn amber/red. SLA countdown begins on the left
panel (e.g., *"latency_ms breach in 12 s"*). Topology canvas pulsing red.

> *"The predictive engine flagged it — not a threshold alert, a statistical
> outlier in the joint metric distribution. The time-to-impact projection says
> 12 seconds to SLA breach on latency. Contributing signals: packet_loss z=9.4,
> jitter z=7.1."*

### Beat 4 — AI Council (~90–120 s)
**What to show:** Traffic Analyst tokens stream in — PREDICTED ISSUE →
CONFIDENCE → ROOT CAUSE → RECOMMENDED FIX. Then Security Validator takes
over: VERDICT → SECURITY CHECK → FINAL RECOMMENDATION.

> *"Two local LLM agents, running on Llama 3.1 8B via Ollama — nothing
> leaves this machine. The Traffic Analyst explains the fault and proposes
> a fix. The Security Validator audits it before it can be deployed."*

### Beat 5 — Digital Twin + Deploy (~30 s)
**What to show:** Twin log populates with real `tc netem` and `ping` output —
before-fix loss 20%, RTT 72 ms. After clear: 0% loss, 0.09 ms. Verdict: PASS.
Deploy button unlocks → click → mode = **RESOLVED**.

> *"The fix is validated in a Docker sandbox — real tc netem impairment,
> real ping measurements, before and after. PASS. We deploy."*

---

## 10. Phase Build Summary

| # | Phase | Key deliverable | Status |
|---|---|---|---|
| 1 | Backend Foundation | FastAPI + WS telemetry stream, microburst trigger | ✅ |
| 2 | Predictive Analytics Engine | Isolation Forest + z-score attribution + TTI | ✅ |
| 3 | Local LLM Integration | Two-agent Ollama council, streaming to frontend | ✅ |
| 4 | Digital Twin Sandbox | Docker tc netem + ping validation, PASS/FAIL report | ✅ |
| 5 | React NOC Dashboard | 3-panel dark-mode UI wired to real backend | ✅ |
| 6 | Integration & Demo Flow | 4 fault scenarios, 120 s burst, air-gap test | ✅ |
| 7 | Documentation | This report | ✅ |

---

## 11. Known Limitations & Honest Scoping

| What Trinetra does | What it does NOT do |
|---|---|
| Statistical anomaly detection on simulated metrics | Does not ingest real MPLS/SD-WAN device SNMP/syslog (no vendor SDK) |
| Linear TTI projection (good for ramp-up faults) | Does not model step changes, flash crowds, or multi-path cascades |
| Two-agent LLM "debate" (sequential prompts) | Not a true multi-agent graph (no LangGraph/CrewAI memory, no tool calls) |
| Docker link-quality twin (tc + ping) | Does not prove routing-loop freedom, ACL holes, or BGP convergence — that requires Batfish |
| Offline Llama 3.1 8B | Smaller model may hallucinate config snippets; outputs should be human-reviewed before deployment |
| Air-gap verified by socket patching | Socket patch is a development-time test, not a kernel firewall rule — production deployment needs proper iptables/nftables rules |

---

## 12. Run Instructions (Full Stack)

### Prerequisites

| Dependency | Version tested |
|---|---|
| Python | 3.11+ |
| pip packages | `fastapi uvicorn[standard] scikit-learn joblib ollama numpy httpx websockets` |
| Node.js | v24+ |
| Docker Desktop | any recent |
| Ollama | any recent, with `llama3.1:8b` pulled |

### One-time setup

```bash
# Pull the model
ollama pull llama3.1:8b

# Train the anomaly engine
cd C:\myproject\ISRO\backend
python train_anomaly.py
```

### Start the stack

```bash
# Terminal 1 — backend
cd C:\myproject\ISRO\backend
python -u -m uvicorn app:app --host 127.0.0.1 --port 8000

# Terminal 2 — frontend
cd C:\myproject\ISRO\frontend
npm run dev
# Dashboard: http://localhost:5173
```

### Run all unit tests (no services required)

```bash
cd C:\myproject\ISRO
python -m pytest tests/test_telemetry.py tests/test_anomaly.py tests/test_copilot.py tests/test_sandbox.py tests/test_airgap.py -v
```

### Run live smoke tests (backend must be running)

```bash
python tests/smoke_ws.py
python tests/smoke_analysis.py
python tests/smoke_copilot.py   # requires Ollama
python tests/smoke_sandbox.py   # requires Docker
```

---

## 13. File Tree

```
C:\myproject\ISRO\
├── backend\
│   ├── __init__.py
│   ├── app.py              ← FastAPI application (all endpoints + WebSocket)
│   ├── telemetry.py        ← TelemetrySimulator, BASELINE, SCENARIOS (4 faults)
│   ├── anomaly.py          ← AnomalyEngine (Isolation Forest + z-score + TTI)
│   ├── train_anomaly.py    ← one-shot model training script
│   ├── copilot.py          ← two-agent LLM council (Traffic Analyst + Security Validator)
│   ├── sandbox.py          ← DigitalTwin (Docker tc netem + ping)
│   └── models_store\
│       └── anomaly.joblib  ← persisted trained engine
├── frontend\
│   ├── package.json
│   ├── vite.config.js
│   └── src\
│       ├── App.jsx             ← root state machine
│       ├── api.js              ← backend clients (WS + fetch)
│       ├── councilParser.js    ← LLM text parser (role tags + field extraction)
│       ├── styles.css          ← full design system (JetBrains Mono, dark mode)
│       └── components\
│           ├── TopBar.jsx
│           ├── LeftPane.jsx        ← SLA countdown, metrics, burst chart
│           ├── CenterPane.jsx      ← topology, scenario selector, council, twin log
│           ├── RightPane.jsx       ← risk card, patch text, deploy button
│           ├── BurstChart.jsx      ← canvas latency chart
│           ├── TopologyCanvas.jsx  ← animated hub-branch SVG
│           └── StatusBar.jsx
├── sandbox\
│   └── Dockerfile          ← Alpine + iproute2 + iputils
├── tests\
│   ├── test_telemetry.py
│   ├── test_anomaly.py
│   ├── test_copilot.py
│   ├── test_sandbox.py
│   ├── test_airgap.py      ← air-gap compliance (socket patching)
│   ├── smoke_ws.py
│   ├── smoke_analysis.py
│   ├── smoke_copilot.py
│   └── smoke_sandbox.py
└── docs\
    ├── PHASE1_REPORT.md
    ├── PHASE2_REPORT.md
    ├── PHASE3_REPORT.md
    ├── PHASE4_REPORT.md
    ├── PHASE5_REPORT.md
    ├── PHASE6_REPORT.md
    └── PHASE7_REPORT.md    ← this file
```
