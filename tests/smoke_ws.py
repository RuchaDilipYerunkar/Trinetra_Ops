"""Live smoke test — connects to the running server, verifies stream + trigger."""

import asyncio
import json
import urllib.request

import websockets

BASE = "http://127.0.0.1:8000"
WS = "ws://127.0.0.1:8000/ws/telemetry"


def trigger_burst():
    req = urllib.request.Request(
        f"{BASE}/trigger/microburst",
        data=json.dumps({"duration_s": 4.0}).encode(),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=5) as r:
        return json.load(r)


async def main():
    async with websockets.connect(WS) as ws:
        # 1. Read a few normal frames.
        normal = json.loads(await ws.recv())
        print(f"[normal] state={normal['state']} "
              f"loss={normal['metrics']['packet_loss_pct']} "
              f"thru={normal['metrics']['throughput_mbps']}")
        assert normal["state"] == "normal"

        # 2. Trigger a micro-burst.
        info = trigger_burst()
        print(f"[trigger] {info}")

        # 3. Read frames until we observe the burst state.
        saw_burst = False
        for _ in range(10):
            frame = json.loads(await ws.recv())
            if frame["state"] == "microburst":
                saw_burst = True
                print(f"[BURST]  loss={frame['metrics']['packet_loss_pct']} "
                      f"latency={frame['metrics']['latency_ms']} "
                      f"thru={frame['metrics']['throughput_mbps']} "
                      f"intensity={frame['burst_intensity']}")
                break
        assert saw_burst, "never observed micro-burst state"

    print("\nSMOKE TEST PASSED — stream + trigger working.")


if __name__ == "__main__":
    asyncio.run(main())
