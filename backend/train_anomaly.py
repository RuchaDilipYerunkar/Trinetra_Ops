"""
Fit the anomaly engine on normal-state baseline telemetry and persist it.

Run once (or whenever the baseline changes):
    cd backend && python train_anomaly.py

Produces models_store/anomaly.joblib, loaded by app.py on startup.
"""

from __future__ import annotations

from pathlib import Path

import joblib

from anomaly import AnomalyEngine
from telemetry import TelemetrySimulator

MODEL_PATH = Path(__file__).resolve().parent / "models_store" / "anomaly.joblib"
N_BASELINE = 600


def collect_baseline(n: int = N_BASELINE) -> list[dict]:
    """Sample the simulator in steady (normal) state."""
    sim = TelemetrySimulator()
    return [sim.sample()["metrics"] for _ in range(n)]


def main():
    print(f"Collecting {N_BASELINE} baseline samples...")
    baseline = collect_baseline()

    print("Fitting Isolation Forest anomaly engine...")
    engine = AnomalyEngine().fit(baseline)

    MODEL_PATH.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(engine, MODEL_PATH)
    print(f"Saved: {MODEL_PATH}")


if __name__ == "__main__":
    main()
