# Phase 3 Report — Local LLM Integration

**Status:** ✅ Complete
**Date:** 2026-06-30

## Objective
Wire a fully offline LLM into the backend that explains the Phase-2 anomaly
in plain English and proposes a remediation — simulating the multi-agent
"collaborative workflow" without the full LangGraph/CrewAI orchestration
overhead.

## What was built

| File | Purpose |
|---|---|
| `backend/copilot.py` | Two-agent council (Traffic Analyst → Security Validator), Ollama streaming |
| `backend/app.py` (updated) | `GET /copilot/status`, `POST /copilot/analyze` |
| `tests/test_copilot.py` | Context-builder unit tests (no Ollama needed) |
| `tests/smoke_copilot.py` | Live end-to-end test against the real model |

## Design: the two-agent council
Rather than a stateful LangGraph, two sequential prompts simulate the debate:

1. **Traffic Analyst** — reads the structured anomaly context (severity,
   metrics, time-to-impact, top contributing signals) and returns a fixed
   format: predicted issue, confidence, root cause, affected scope,
   recommended fix.
2. **Security Validator** — receives the Traffic Analyst's proposed fix and
   audits it, returning: verdict (APPROVED / APPROVED WITH CHANGES /
   REJECTED), security check, final recommendation.

Both stream token-by-token to the client, role-tagged
(`[TRAFFIC ANALYST]` / `[SECURITY VALIDATOR]`) for direct display in the
React center panel (Phase 5).

## Model
`llama3.1:8b` via local Ollama daemon (`localhost:11434`). Overridable via
`OLLAMA_MODEL` env var (e.g. `phi3` for lower-spec hardware).

## API contract (consumed by Phase 5 & 6)

| Endpoint | Method | Purpose |
|---|---|---|
| `/copilot/status` | GET | `{"model": "llama3.1:8b", "available": bool}` |
| `/copilot/analyze` | POST | Streams `text/plain`, role-tagged council output |

## Verification

- **Unit tests** (`test_copilot.py`): context-builder formats severity,
  metrics, time-to-impact, top contributors correctly; handles the
  no-anomaly case without crashing — **all passing**.
- **Live smoke test** (`smoke_copilot.py`): real Ollama daemon, real
  `llama3.1:8b`, real two-stage streamed generation. Triggered a
  micro-burst, got back a coherent, correctly-formatted response from both
  agents — **PASS**. Sample output:
  - Traffic Analyst correctly identified packet loss + jitter, proposed a
    QoS reprioritization fix.
  - Security Validator reviewed it, returned `APPROVED WITH CHANGES` with a
    monitoring caveat — exactly the cross-checking behavior the council is
    meant to produce.

## Bug found during verification
First live run threw a client-side `TimeoutError` — not a backend bug, but
the smoke test's HTTP timeout (10s) was far too short for an 8B model
generating two full structured responses on CPU (took ~1–2 min). Fixed by
raising the smoke test's timeout to 240s. The backend streaming endpoint
itself was correct throughout — confirmed by the `[TRAFFIC ANALYST]` header
already having arrived before the timeout fired.

## Air-gap posture
All inference happens via `localhost:11434` (Ollama daemon on the same
machine). No outbound calls. Confirmed by the model running successfully
with no internet dependency once pulled.

## What Phase 5/6 consume
The React dashboard's center panel calls `POST /copilot/analyze` and
renders the streamed, role-tagged text live — this is demo beat 4 ("The AI
Fix"). The Security Validator's verdict can gate whether "Deploy Fix"
unlocks in Phase 6.

## Run instructions
```bash
# Requires Ollama running with the model pulled:
#   ollama pull llama3.1:8b
cd backend && python -m uvicorn app:app --host 127.0.0.1 --port 8000 --reload
python ../tests/smoke_copilot.py
```
