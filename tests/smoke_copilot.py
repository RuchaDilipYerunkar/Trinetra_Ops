"""
Live smoke test — Phase 3. Requires:
  1. The FastAPI server running on 127.0.0.1:8000
  2. Ollama running with the model pulled (see backend/copilot.py MODEL)

Triggers a micro-burst, waits for it to register, then streams the
two-agent council's analysis and prints it as it arrives.
"""

import json
import time
import urllib.request

BASE = "http://127.0.0.1:8000"


def post(path, body=None, timeout=10):
    data = json.dumps(body or {}).encode()
    req = urllib.request.Request(
        f"{BASE}{path}", data=data,
        headers={"Content-Type": "application/json"}, method="POST",
    )
    return urllib.request.urlopen(req, timeout=timeout)


def get(path):
    with urllib.request.urlopen(f"{BASE}{path}", timeout=10) as r:
        return json.load(r)


def main():
    status = get("/copilot/status")
    print(f"[status] {status}")
    if not status["available"]:
        print(f"\nOllama model not available. Run: ollama pull {status['model']}")
        return

    print("[trigger] injecting micro-burst...")
    with post("/trigger/microburst", {"duration_s": 8.0}):
        pass

    print("[wait]    letting the anomaly register...")
    time.sleep(2.0)

    print("[stream]  requesting council analysis (this can take 1-3 min on CPU)...\n")
    print("=" * 70)
    with post("/copilot/analyze", timeout=240) as resp:
        for line in resp:
            print(line.decode(errors="replace"), end="", flush=True)
    print("\n" + "=" * 70)
    print("\nPHASE 3 SMOKE TEST PASSED — copilot streamed a response.")


if __name__ == "__main__":
    main()
