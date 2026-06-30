# Phase 2 Report — Predictive Fault Analytics Engine

**Status:** ✅ Complete
**Date:** 2026-06-30

## Objective
Detect precursor conditions (not threshold breaches) on the live telemetry stream,
attribute *why* risk is elevated, and compute a *time-to-impact* countdown — answering
operator questions Q1 (what fails next & when) and Q2 (why).

## What was built

| File | Purpose |
|---|---|
| `backend/anomaly.py` | `AnomalyEngine` — Isolation Forest verdict + z-score attribution + TTI |
| `backend/train_anomaly.py` | fits the engine on baseline samples, saves `models_store/anomaly.joblib` |
| `backend/app.py` (updated) | loads engine, keeps rolling history, attaches `analysis` to each frame; new `GET /sla` |
| `tests/test_anomaly.py` | unit tests (4) |
| `tests/smoke_analysis.py` | live end-to-end analysis test |

## How it works

1. **Anomaly verdict** — Isolation Forest (200 trees, 2% contamination) over the
   5-metric vector. Unsupervised: fit on normal baseline, flags outliers live.
2. **Attribution (Q2)** — per-metric z-score vs learned baseline; top-3 contributors
   reported as `contributing_metrics`.
3. **Time-to-impact (Q1)** — linear fit over the last 8 samples per metric, projected
   to its SLA limit; reports the soonest breach `{metric, seconds}`. Horizon capped
   at 120s.
4. **Severity band** — derived from TTI: ≤10s `critical`, ≤30s `high`, else `elevated`;
   `normal` when nothing trends.

## SLA limits

| Metric | Limit | Breach when |
|---|---|---|
| latency_ms | 50 | above |
| jitter_ms | 10 | above |
| packet_loss_pct | 1.0 | above |
| throughput_mbps | 500 | below |
| interface_util_pct | 90 | above |

## Enriched frame — new `analysis` block (consumed by Phases 3 & 5)
```json
"analysis": {
  "is_anomaly": true,
  "score": -0.0421,
  "contributing_metrics": [
    {"metric": "packet_loss_pct", "z": 9.4},
    {"metric": "jitter_ms", "z": 7.1},
    {"metric": "latency_ms", "z": 5.8}
  ],
  "time_to_impact": {"metric": "latency_ms", "seconds": 12.1},
  "severity": "high"
}
```

## Verification

- **Unit tests** — normal verdict (<15% false positives at 2% contamination), burst
  flagged with correct culprits, finite TTI during rising burst, analysis block shape.
  **All 4 passing.**
- **Live smoke test** — normal (`severity=normal`, no TTI) → trigger → escalation:
  `severity=high, tti=12.1s on latency_ms, why=[packet_loss, jitter, latency]`.
  **Passed.**

## What Phase 3 consumes
The LLM (Phase 3) receives the `analysis` block as structured context — `severity`,
`contributing_metrics`, and `time_to_impact` — to generate a plain-English explanation
and a remediation script (answering Q3).

## Run instructions
```bash
cd backend
python train_anomaly.py            # fit + save the engine (run once)
python -m uvicorn app:app --host 127.0.0.1 --port 8000
# then: python ../tests/smoke_analysis.py
```
