"""
Mock telemetry generator — Trinetra Ops, Phase 1.

Stands in for the eBPF/Telegraf/Prometheus sensory stack. Produces a realistic
stream of network metrics for a set of nodes, and supports injecting a transient
"micro-burst" anomaly that the predictive engine (Phase 2) must catch.

The shared TelemetrySimulator instance is the single source of truth that both
the WebSocket stream and the micro-burst trigger endpoint operate on.
"""

from __future__ import annotations

import random
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Literal

State = Literal["normal", "microburst", "degrading"]

# Baseline operating point for a healthy hub-spoke link.
BASELINE = {
    "latency_ms":        12.0,   # round-trip latency
    "jitter_ms":         1.0,    # latency variance
    "packet_loss_pct":   0.05,   # dropped packets
    "throughput_mbps":   850.0,  # link throughput
    "interface_util_pct": 45.0,  # interface saturation
}

# How much each metric moves during a micro-burst (multiplier or absolute delta).
BURST_EFFECT = {
    "latency_ms":        6.0,    # x6 latency spike
    "jitter_ms":         12.0,   # x12 jitter
    "packet_loss_pct":   18.0,   # x18 packet loss
    "throughput_mbps":   0.45,   # collapses to 45% (queues saturate)
    "interface_util_pct": 2.1,   # x2.1 utilisation -> near saturation
}

NODES = ["HUB-01", "BRANCH-A", "BRANCH-B", "DC-CORE"]


@dataclass
class TelemetrySimulator:
    """Stateful generator. One shared instance lives for the app lifetime."""

    node: str = "HUB-01"
    _burst_until: float = 0.0          # epoch seconds; burst active while now < this
    _burst_peak: float = 0.0           # epoch seconds of burst peak intensity
    _tick: int = field(default=0)

    # ── micro-burst control ────────────────────────────────────────────────
    def inject_microburst(self, duration_s: float = 6.0) -> dict:
        """Trigger a transient micro-burst lasting `duration_s` seconds."""
        now = time.time()
        self._burst_until = now + duration_s
        self._burst_peak = now + duration_s * 0.35   # intensity peaks early then decays
        return {
            "injected_at": _iso(now),
            "duration_s": duration_s,
            "node": self.node,
        }

    def _burst_intensity(self, now: float) -> float:
        """0.0 when no burst; ramps to 1.0 at peak, decays back to 0 by end."""
        if now >= self._burst_until:
            return 0.0
        # Triangular envelope: rise to peak, then linear decay to burst end.
        if now <= self._burst_peak:
            span = max(self._burst_peak - (self._burst_until - 6.0), 1e-6)
            return min(1.0, (now - (self._burst_until - 6.0)) / span)
        span = max(self._burst_until - self._burst_peak, 1e-6)
        return max(0.0, (self._burst_until - now) / span)

    def current_state(self, now: float | None = None) -> State:
        now = now or time.time()
        return "microburst" if now < self._burst_until else "normal"

    # ── sample generation ──────────────────────────────────────────────────
    def sample(self) -> dict:
        """Produce one telemetry sample following the message contract."""
        now = time.time()
        self._tick += 1
        intensity = self._burst_intensity(now)

        metrics = {}
        for name, base in BASELINE.items():
            noise = random.gauss(0, base * 0.03)      # ~3% gaussian jitter
            value = base + noise

            if intensity > 0:
                effect = BURST_EFFECT[name]
                if name == "throughput_mbps":
                    # throughput collapses toward the effect fraction
                    target = base * effect
                    value = base + (target - base) * intensity
                else:
                    # other metrics scale up toward base * effect
                    target = base * effect
                    value = base + (target - base) * intensity

            metrics[name] = round(max(0.0, value), 3)

        return {
            "timestamp": _iso(now),
            "tick": self._tick,
            "node": self.node,
            "state": self.current_state(now),
            "burst_intensity": round(intensity, 3),
            "metrics": metrics,
        }


def _iso(epoch: float) -> str:
    return datetime.fromtimestamp(epoch, tz=timezone.utc).isoformat()


# Module-level shared instance — imported by the FastAPI app.
simulator = TelemetrySimulator()
