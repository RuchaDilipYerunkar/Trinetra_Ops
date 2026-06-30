"""Phase 2 tests — anomaly engine behaviour."""

import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from anomaly import AnomalyEngine, SLA
from telemetry import TelemetrySimulator, BASELINE


def _baseline(n=400):
    sim = TelemetrySimulator()
    return [sim.sample()["metrics"] for _ in range(n)]


def test_fit_and_normal_verdict():
    """Normal metrics should not be flagged as anomalies (most of the time)."""
    engine = AnomalyEngine().fit(_baseline())
    sim = TelemetrySimulator()
    flagged = sum(engine.score(sim.sample()["metrics"])["is_anomaly"] for _ in range(100))
    # Contamination is 2%, so expect very few false positives.
    assert flagged < 15, f"too many false positives: {flagged}/100"


def test_microburst_is_flagged():
    """A micro-burst frame should be flagged anomalous with the right culprits."""
    engine = AnomalyEngine().fit(_baseline())
    sim = TelemetrySimulator()
    sim.inject_microburst(duration_s=3.0)
    time.sleep(0.6)

    burst = sim.sample()["metrics"]
    verdict = engine.score(burst)
    assert verdict["is_anomaly"], "micro-burst not flagged"
    # Packet loss or latency should be among the top contributors.
    top = {c["metric"] for c in verdict["contributing_metrics"]}
    assert top & {"packet_loss_pct", "latency_ms", "throughput_mbps"}


def test_time_to_impact_during_rising_burst():
    """As a burst ramps, TTI should produce a finite countdown."""
    engine = AnomalyEngine().fit(_baseline())
    sim = TelemetrySimulator()

    history = [sim.sample()["metrics"] for _ in range(5)]
    sim.inject_microburst(duration_s=5.0)
    # Feed a few rising-edge samples.
    for _ in range(5):
        time.sleep(0.2)
        history.append(sim.sample()["metrics"])

    tti = engine.time_to_impact(history, interval_s=0.5)
    assert tti is not None, "expected a time-to-impact during rising burst"
    assert tti["seconds"] >= 0
    assert tti["metric"] in SLA


def test_analyze_block_shape():
    """The analysis block has all fields the dashboard/LLM consume."""
    engine = AnomalyEngine().fit(_baseline())
    sim = TelemetrySimulator()
    history = [sim.sample()["metrics"] for _ in range(6)]
    block = engine.analyze(history[-1], history, interval_s=0.5)
    for key in ("is_anomaly", "score", "contributing_metrics", "time_to_impact", "severity"):
        assert key in block, f"missing {key}"
    assert block["severity"] in ("normal", "elevated", "high", "critical")


if __name__ == "__main__":
    test_fit_and_normal_verdict()
    test_microburst_is_flagged()
    test_time_to_impact_during_rising_burst()
    test_analyze_block_shape()
    print("All Phase 2 anomaly tests passed.")
