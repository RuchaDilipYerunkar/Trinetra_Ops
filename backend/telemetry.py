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
    "latency_ms":        12.0,
    "jitter_ms":         1.0,
    "packet_loss_pct":   0.05,
    "throughput_mbps":   850.0,
    "interface_util_pct": 45.0,
}

# Four distinct fault scenario profiles (multipliers against BASELINE).
# Each models the characteristic metric signature of a different fault class.
SCENARIOS: dict[str, dict] = {
    # S1 — Progressive congestion / micro-burst (original behaviour)
    "congestion": {
        "label": "Progressive Congestion Buildup",
        "description": "Sustained micro-burst traffic spike saturating the hub-spoke link queue, causing packet loss and throughput collapse.",
        "effect": {
            "latency_ms":        6.0,
            "jitter_ms":         12.0,
            "packet_loss_pct":   18.0,
            "throughput_mbps":   0.45,
            "interface_util_pct": 2.1,
        },
    },
    # S2 — BGP route flap: latency/jitter dominate, moderate loss, throughput stable-ish
    "bgp_flap": {
        "label": "BGP Route Flap Cascade",
        "description": "BGP adjacency instability causing repeated route withdrawal and re-advertisement, inducing latency spikes and jitter bursts as traffic oscillates between paths.",
        "effect": {
            "latency_ms":        9.0,
            "jitter_ms":         22.0,
            "packet_loss_pct":   8.0,
            "throughput_mbps":   0.72,
            "interface_util_pct": 1.6,
        },
    },
    # S3 — MPLS underlay failure: heavy packet loss + throughput collapse, high latency
    "mpls_failure": {
        "label": "Intermittent MPLS Underlay Failure",
        "description": "Partial MPLS label-switched path failure causing tunnel degradation, packet blackholing, and rerouting over a severely degraded backup path.",
        "effect": {
            "latency_ms":        14.0,
            "jitter_ms":         8.0,
            "packet_loss_pct":   32.0,
            "throughput_mbps":   0.28,
            "interface_util_pct": 1.9,
        },
    },
    # S4 — Policy drift: slow interface saturation creep (shows Prophet's trend prediction)
    "policy_drift": {
        "label": "Controller Misconfiguration / Policy Drift",
        "description": "SD-WAN controller misconfiguration causing gradual QoS policy drift, slowly saturating the interface utilization and creeping latency without triggering threshold alerts.",
        "effect": {
            "latency_ms":        2.8,
            "jitter_ms":         3.5,
            "packet_loss_pct":   3.0,
            "throughput_mbps":   0.81,
            "interface_util_pct": 1.95,
        },
    },
}

NODES = ["HUB-01", "BRANCH-A", "BRANCH-B", "DC-CORE"]


@dataclass
class TelemetrySimulator:
    """Stateful generator. One shared instance lives for the app lifetime."""

    node: str = "HUB-01"
    _burst_until: float = 0.0
    _burst_peak: float = 0.0
    _tick: int = field(default=0)
    _active_scenario: str = "congestion"

    # ── fault injection ────────────────────────────────────────────────────
    def inject_microburst(self, duration_s: float = 6.0) -> dict:
        """Inject the currently selected scenario for `duration_s` seconds."""
        now = time.time()
        self._burst_until = now + duration_s
        self._burst_peak = now + duration_s * 0.35
        return {
            "injected_at": _iso(now),
            "duration_s": duration_s,
            "scenario": self._active_scenario,
            "node": self.node,
        }

    def inject_scenario(self, scenario: str, duration_s: float = 120.0) -> dict:
        """Select and immediately inject a named fault scenario."""
        if scenario not in SCENARIOS:
            raise ValueError(f"Unknown scenario: {scenario}. Choose from {list(SCENARIOS)}")
        self._active_scenario = scenario
        return self.inject_microburst(duration_s)

    @property
    def active_scenario(self) -> str:
        return self._active_scenario

    @property
    def active_scenario_meta(self) -> dict:
        return SCENARIOS[self._active_scenario]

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
        effect = SCENARIOS[self._active_scenario]["effect"]

        metrics = {}
        for name, base in BASELINE.items():
            noise = random.gauss(0, base * 0.03)
            value = base + noise

            if intensity > 0:
                multiplier = effect[name]
                if name == "throughput_mbps":
                    target = base * multiplier
                else:
                    target = base * multiplier
                value = base + (target - base) * intensity

            metrics[name] = round(max(0.0, value), 3)

        return {
            "timestamp": _iso(now),
            "tick": self._tick,
            "node": self.node,
            "state": self.current_state(now),
            "burst_intensity": round(intensity, 3),
            "scenario": self._active_scenario,
            "metrics": metrics,
        }


def _iso(epoch: float) -> str:
    return datetime.fromtimestamp(epoch, tz=timezone.utc).isoformat()


# Module-level shared instance — imported by the FastAPI app.
simulator = TelemetrySimulator()
