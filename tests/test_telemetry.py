"""Phase 1 tests — telemetry simulator behaviour."""

import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from telemetry import TelemetrySimulator, BASELINE


def test_sample_contract():
    """A sample has all required fields and every baseline metric."""
    sim = TelemetrySimulator()
    s = sim.sample()
    for key in ("timestamp", "tick", "node", "state", "burst_intensity", "metrics"):
        assert key in s, f"missing field: {key}"
    for metric in BASELINE:
        assert metric in s["metrics"], f"missing metric: {metric}"
    assert s["state"] == "normal"


def test_normal_metrics_near_baseline():
    """Without a burst, metrics stay within ~15% of baseline."""
    sim = TelemetrySimulator()
    for _ in range(50):
        m = sim.sample()["metrics"]
        for name, base in BASELINE.items():
            assert abs(m[name] - base) < base * 0.15, f"{name} drifted too far"


def test_microburst_spikes_then_recovers():
    """After injection, packet loss spikes; after it ends, it recovers."""
    sim = TelemetrySimulator()
    sim.inject_microburst(duration_s=1.0)

    # During the burst, packet loss should rise well above baseline.
    time.sleep(0.3)
    during = sim.sample()
    assert during["state"] == "microburst"
    assert during["metrics"]["packet_loss_pct"] > BASELINE["packet_loss_pct"] * 3
    assert during["metrics"]["throughput_mbps"] < BASELINE["throughput_mbps"]

    # After it ends, state returns to normal.
    time.sleep(1.0)
    after = sim.sample()
    assert after["state"] == "normal"


if __name__ == "__main__":
    test_sample_contract()
    test_normal_metrics_near_baseline()
    test_microburst_spikes_then_recovers()
    print("All Phase 1 telemetry tests passed.")
