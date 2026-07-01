"""
Air-gap compliance check — Phase 6.

Verifies that the Trinetra Ops backend makes ZERO outbound network calls
during a full simulated demo cycle. The check patches socket.create_connection
and socket.getaddrinfo to intercept any connection attempt that isn't
127.0.0.1 / localhost, asserting there are none.

Run standalone (no server needed):
    cd backend && python ../tests/test_airgap.py
"""

import sys
import socket
import time
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

ALLOWED_HOSTS = {"127.0.0.1", "localhost", "::1"}
outbound_violations: list[tuple] = []

_real_create_connection = socket.create_connection
_real_getaddrinfo = socket.getaddrinfo


def _patched_create_connection(address, *args, **kwargs):
    host = address[0] if isinstance(address, (tuple, list)) else address
    if host not in ALLOWED_HOSTS:
        outbound_violations.append(("create_connection", host, address))
        raise ConnectionRefusedError(
            f"AIR-GAP VIOLATION: outbound connection to {host} blocked"
        )
    return _real_create_connection(address, *args, **kwargs)


def _patched_getaddrinfo(host, *args, **kwargs):
    if host not in ALLOWED_HOSTS and not str(host).startswith("127."):
        outbound_violations.append(("getaddrinfo", host))
    return _real_getaddrinfo(host, *args, **kwargs)


def run_demo_cycle():
    """Exercise the full platform pipeline without making any network calls."""
    from telemetry import TelemetrySimulator, SCENARIOS
    from anomaly import AnomalyEngine
    from copilot import build_context

    sim = TelemetrySimulator()

    # Fit anomaly engine on baseline.
    baseline = [sim.sample()["metrics"] for _ in range(100)]
    engine = AnomalyEngine().fit(baseline)

    history = []
    results = {}

    # --- Steady state ---
    for _ in range(10):
        f = sim.sample()
        history.append(f["metrics"])
        engine.analyze(f["metrics"], history, 0.5)
    results["steady_state"] = "ok"

    # --- Inject all 4 scenarios ---
    for scenario_id in SCENARIOS:
        sim.inject_scenario(scenario_id, duration_s=3.0)
        time.sleep(0.1)
        f = sim.sample()
        history.append(f["metrics"])
        a = engine.analyze(f["metrics"], history, 0.5)
        f["analysis"] = a
        ctx = build_context(f)
        assert scenario_id in ctx or SCENARIOS[scenario_id]["label"] in ctx, \
            f"Scenario label missing from LLM context for {scenario_id}"
        results[f"scenario_{scenario_id}"] = "ok"

    return results


def main():
    print("Trinetra Ops — Air-Gap Compliance Check")
    print("=" * 50)
    print("Patching socket layer to intercept outbound calls...")

    with patch("socket.create_connection", _patched_create_connection), \
         patch("socket.getaddrinfo", _patched_getaddrinfo):
        results = run_demo_cycle()

    print("\nDemo cycle results:")
    for k, v in results.items():
        print(f"  {k}: {v}")

    print(f"\nOutbound connection attempts detected: {len(outbound_violations)}")

    if outbound_violations:
        print("\nVIOLATIONS:")
        for v in outbound_violations:
            print(f"  {v}")
        print("\nFAIL — air-gap compliance check FAILED")
        sys.exit(1)
    else:
        print("\nPASS — zero outbound network calls during full demo cycle.")
        print("All processing (telemetry, anomaly detection, context building)")
        print("runs entirely on local in-process code. No internet dependency.")


if __name__ == "__main__":
    main()
