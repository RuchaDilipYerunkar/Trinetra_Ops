# त्रिनेत्र (Trinetra) Ops

**Air-Gapped Predictive Copilot for Secure MPLS/SD-WAN Operations** — ISRO H2S Hackathon (Topic 13)

An offline, on-premises AIOps platform that predicts network degradation before SLA
breach, explains it in plain English via a local LLM, validates the fix in a sandboxed
digital twin, and never makes a single outbound network call.

## Prototype Architecture

```
React NOC Dashboard  (dark mode, 3 panels)
        |  WebSocket (bi-directional, live)
FastAPI Backend
   ├── Mock Telemetry Generator   (sensory stack stand-in)
   ├── Scikit-Learn Anomaly Engine (Isolation Forest / SVM / PCA) + time-to-impact
   ├── Ollama + Llama-3 8B          (explanation + remediation script)
   └── Docker Sandbox               (digital twin reachability check = Batfish proof)

Optional: ChromaDB RAG over runbooks/SOPs · STM32/ARM hardware micro-burst trigger
```

Everything runs locally — zero internet at runtime (air-gap compliant).

## Project Structure

```
backend/          FastAPI app: telemetry, anomaly engine, LLM, sandbox glue
  models_store/   Saved scikit-learn models
frontend/         ReactJS SPA (Tailwind + Framer Motion)
sandbox/          Dockerfile + scripts for the network digital twin
knowledge_base/   Runbooks + SOPs for optional RAG
  runbooks/
  sops/
hardware/         Optional STM32 / ARM trigger firmware + serial bridge
docs/             Architecture diagrams, design rationale, demo script
tests/            Scenario validation + air-gap compliance checks
```

## Build Phases

| # | Phase | Deliverable |
|---|---|---|
| 1 | Backend foundation | FastAPI + WebSocket + mock telemetry |
| 2 | Predictive engine | Scikit-Learn anomaly detection + countdown |
| 3 | Local LLM | Ollama Llama-3 explanation + fix script |
| 4 | Digital twin sandbox | Docker reachability validation |
| 5 | React dashboard | 3-panel dark-mode NOC UI |
| 6 | Integration & demo flow | 5-beat end-to-end demo |
| 7 | Documentation & presentation | Docs, air-gap proof, slides |

## Demo Flow (5 beats)

1. **Steady State** — dashboard plots calm green traffic
2. **Trigger** — inject micro-burst (API or hardware button)
3. **Countdown** — UI turns red, model flags anomaly, time-to-impact timer starts
4. **AI Fix** — Llama-3 streams explanation + config patch
5. **Resolution** — operator clicks Deploy, sandbox returns OK, UI back to green
