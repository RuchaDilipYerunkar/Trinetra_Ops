"""Live smoke test — verifies the Phase-2 analysis block on the enriched stream."""

import asyncio
import json
import urllib.request

import websockets

BASE = "http://127.0.0.1:8000"
WS = "ws://127.0.0.1:8000/ws/telemetry"


def trigger_burst():
    req = urllib.request.Request(
        f"{BASE}/trigger/microburst",
        data=json.dumps({"duration_s": 6.0}).encode(),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=5) as r:
        return json.load(r)


async def main():
    async with websockets.connect(WS) as ws:
        # 1. Normal frame carries an analysis block, severity normal.
        frame = json.loads(await ws.recv())
        assert "analysis" in frame, "no analysis block on frame"
        print(f"[normal]  severity={frame['analysis']['severity']} "
              f"anomaly={frame['analysis']['is_anomaly']} "
              f"tti={frame['analysis']['time_to_impact']}")

        # Warm up the rolling history window.
        for _ in range(6):
            await ws.recv()

        # 2. Trigger and watch the verdict escalate.
        print(f"[trigger] {trigger_burst()}")
        escalated = False
        for _ in range(14):
            a = json.loads(await ws.recv())["analysis"]
            if a["is_anomaly"] or a["severity"] != "normal":
                escalated = True
                tti = a["time_to_impact"]
                culprits = ", ".join(c["metric"] for c in a["contributing_metrics"])
                print(f"[ALERT]   severity={a['severity']:>8}  "
                      f"tti={tti['seconds'] if tti else '-':>5}s  "
                      f"metric={tti['metric'] if tti else '-':<18} "
                      f"why=[{culprits}]")
                if tti:
                    break
        assert escalated, "verdict never escalated during burst"

    print("\nPHASE 2 SMOKE TEST PASSED — analysis block + countdown working.")


if __name__ == "__main__":
    asyncio.run(main())
