"""Phase 3 tests — copilot context building (no Ollama daemon required)."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from copilot import build_context


def test_build_context_includes_key_fields():
    frame = {
        "node": "HUB-01",
        "metrics": {
            "latency_ms": 55.7,
            "jitter_ms": 8.2,
            "packet_loss_pct": 0.9,
            "throughput_mbps": 510.0,
            "interface_util_pct": 88.0,
        },
        "analysis": {
            "severity": "high",
            "is_anomaly": True,
            "time_to_impact": {"metric": "latency_ms", "seconds": 12.1},
            "contributing_metrics": [
                {"metric": "packet_loss_pct", "z": 9.4},
                {"metric": "jitter_ms", "z": 7.1},
            ],
        },
    }
    ctx = build_context(frame)
    assert "HUB-01" in ctx
    assert "high" in ctx
    assert "12.1s" in ctx
    assert "latency_ms" in ctx
    assert "packet_loss_pct: z=9.4" in ctx


def test_build_context_handles_no_anomaly():
    """Should not crash when there's no time_to_impact / contributing_metrics."""
    frame = {
        "node": "HUB-01",
        "metrics": {"latency_ms": 12.0},
        "analysis": {"severity": "normal", "is_anomaly": False,
                     "time_to_impact": None, "contributing_metrics": []},
    }
    ctx = build_context(frame)
    assert "normal" in ctx
    assert "Time-to-impact" not in ctx  # omitted when None


if __name__ == "__main__":
    test_build_context_includes_key_fields()
    test_build_context_handles_no_anomaly()
    print("All Phase 3 context-builder tests passed.")
