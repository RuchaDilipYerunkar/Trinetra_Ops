"""
Live smoke test — Phase 4. Requires Docker Desktop running.

Builds the twin image, spins up twin-hub/twin-branch, injects a degraded
link matching a simulated micro-burst, then validates the fix restores
reachability. Prints the full before/after report.
"""

import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from sandbox import is_available, twin
from telemetry import TelemetrySimulator


def main():
    print("[check]  Docker daemon reachable?", is_available())
    if not is_available():
        print("Start Docker Desktop and retry.")
        return

    print("[setup]  building image + topology (first run can take ~30s)...")
    twin.ensure_topology()

    sim = TelemetrySimulator()
    sim.inject_microburst(duration_s=5.0)
    time.sleep(1.0)
    burst_metrics = sim.sample()["metrics"]
    print(f"[inject] degraded metrics: latency={burst_metrics['latency_ms']}ms "
          f"loss={burst_metrics['packet_loss_pct']}%")

    print("[validate] reproducing degradation on twin, applying fix, re-measuring...")
    report = twin.validate_fix(burst_metrics)
    print(json.dumps(report, indent=2))

    assert report["verdict"] == "PASS", f"expected PASS, got {report['verdict']}"
    print("\nPHASE 4 SMOKE TEST PASSED — digital twin validated the fix.")


if __name__ == "__main__":
    main()
