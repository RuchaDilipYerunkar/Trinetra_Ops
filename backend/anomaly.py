"""
Predictive fault analytics engine — Trinetra Ops, Phase 2.

Three jobs:
  1. Anomaly verdict      — Isolation Forest over the metric vector (unsupervised).
  2. Why (attribution)    — per-metric z-score vs the learned baseline.
  3. Time-to-impact (TTI) — linear extrapolation of each metric toward its SLA
                            limit; reports the soonest projected breach.

This answers the three operator questions:
  Q1 what fails next & when  -> TTI (metric + seconds)
  Q2 why is risk elevated    -> contributing metrics (z-scores)
  Q3 corrective action       -> handed to the LLM in Phase 3

The engine is fit on normal-state baseline samples (see train_anomaly.py) and then
scores live frames. Pure Python/numpy/sklearn — no network calls.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from sklearn.ensemble import IsolationForest

from telemetry import BASELINE

# Stable feature order shared across fit/score.
FEATURES = list(BASELINE.keys())

# SLA limits per metric. direction = which side of the limit is a breach.
SLA = {
    "latency_ms":         {"limit": 50.0,  "direction": "above"},
    "jitter_ms":          {"limit": 10.0,  "direction": "above"},
    "packet_loss_pct":    {"limit": 1.0,   "direction": "above"},
    "throughput_mbps":    {"limit": 500.0, "direction": "below"},
    "interface_util_pct": {"limit": 90.0,  "direction": "above"},
}

# Ignore projected breaches further out than this (too far to act on).
TTI_HORIZON_S = 120.0


@dataclass
class AnomalyEngine:
    contamination: float = 0.02
    model: IsolationForest | None = None
    mean_: np.ndarray | None = None
    std_: np.ndarray | None = None

    # ── training ─────────────────────────────────────────────────────────────
    def fit(self, samples: list[dict]) -> "AnomalyEngine":
        """Fit on a list of metric dicts (normal-state baseline)."""
        X = self._matrix(samples)
        self.mean_ = X.mean(axis=0)
        self.std_ = X.std(axis=0) + 1e-9
        self.model = IsolationForest(
            n_estimators=200,
            contamination=self.contamination,
            random_state=42,
        )
        self.model.fit(X)
        return self

    @property
    def fitted(self) -> bool:
        return self.model is not None

    # ── scoring ──────────────────────────────────────────────────────────────
    def score(self, metrics: dict) -> dict:
        """Return the anomaly verdict + attribution for one frame."""
        if not self.fitted:
            raise RuntimeError("AnomalyEngine not fitted")

        x = self._vec(metrics).reshape(1, -1)
        raw = float(self.model.decision_function(x)[0])  # higher = more normal
        is_anomaly = self.model.predict(x)[0] == -1

        # Per-metric z-scores → which signals drove the anomaly (Q2).
        z = (self._vec(metrics) - self.mean_) / self.std_
        contributions = sorted(
            ({"metric": f, "z": round(float(zi), 2)} for f, zi in zip(FEATURES, z)),
            key=lambda c: abs(c["z"]),
            reverse=True,
        )

        return {
            "is_anomaly": bool(is_anomaly),
            "score": round(raw, 4),
            "contributing_metrics": contributions[:3],
        }

    # ── time-to-impact ─────────────────────────────────────────────────────────
    @staticmethod
    def time_to_impact(history: list[dict], interval_s: float,
                       window: int = 8) -> dict | None:
        """
        Project the soonest SLA breach from a rolling window of recent metrics.
        `history` is a list of metric dicts, most recent last. Returns
        {metric, seconds} for the soonest breach, or None if nothing is trending.
        """
        if len(history) < 3:
            return None

        recent = history[-window:]
        t = np.arange(len(recent), dtype=float)
        soonest, culprit = None, None

        for feature, cfg in SLA.items():
            y = np.array([h[feature] for h in recent], dtype=float)
            slope = np.polyfit(t, y, 1)[0]      # units per tick
            current = y[-1]
            limit = cfg["limit"]

            if cfg["direction"] == "above":
                if slope <= 1e-6:
                    continue
                tti = 0.0 if current >= limit else (limit - current) / slope * interval_s
            else:  # breach when metric falls below limit
                if slope >= -1e-6:
                    continue
                tti = 0.0 if current <= limit else (current - limit) / (-slope) * interval_s

            if tti <= TTI_HORIZON_S and (soonest is None or tti < soonest):
                soonest, culprit = tti, feature

        if soonest is None:
            return None
        return {"metric": culprit, "seconds": round(soonest, 1)}

    # ── verdict assembly ───────────────────────────────────────────────────────
    def analyze(self, metrics: dict, history: list[dict],
                interval_s: float) -> dict:
        """Full analysis block attached to a telemetry frame."""
        verdict = self.score(metrics)
        tti = self.time_to_impact(history, interval_s)
        verdict["time_to_impact"] = tti
        verdict["severity"] = _severity(verdict["is_anomaly"], tti)
        return verdict

    # ── helpers ────────────────────────────────────────────────────────────────
    def _vec(self, metrics: dict) -> np.ndarray:
        return np.array([metrics[f] for f in FEATURES], dtype=float)

    def _matrix(self, samples: list[dict]) -> np.ndarray:
        return np.array([[s[f] for f in FEATURES] for s in samples], dtype=float)


def _severity(is_anomaly: bool, tti: dict | None) -> str:
    """Map verdict + TTI to an operator-facing severity band."""
    if tti is not None:
        s = tti["seconds"]
        if s <= 10:
            return "critical"
        if s <= 30:
            return "high"
        return "elevated"
    if is_anomaly:
        return "elevated"
    return "normal"
