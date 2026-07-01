"""Phase 4 tests — sandbox parsing logic (no Docker daemon required)."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from sandbox import DigitalTwin

SAMPLE_PING_OK = """PING twin-branch (172.18.0.3): 56 data bytes
64 bytes from 172.18.0.3: seq=0 ttl=64 time=0.123 ms
64 bytes from 172.18.0.3: seq=1 ttl=64 time=0.110 ms
64 bytes from 172.18.0.3: seq=2 ttl=64 time=0.140 ms
64 bytes from 172.18.0.3: seq=3 ttl=64 time=0.115 ms
64 bytes from 172.18.0.3: seq=4 ttl=64 time=0.130 ms

--- twin-branch ping statistics ---
5 packets transmitted, 5 packets received, 0% packet loss
round-trip min/avg/max = 0.110/0.124/0.140 ms
"""

SAMPLE_PING_DEGRADED = """PING twin-branch (172.18.0.3): 56 data bytes
64 bytes from 172.18.0.3: seq=0 ttl=64 time=55.123 ms
64 bytes from 172.18.0.3: seq=2 ttl=64 time=58.140 ms

--- twin-branch ping statistics ---
5 packets transmitted, 2 packets received, 60% packet loss
round-trip min/avg/max = 55.123/56.630/58.140 ms
"""


class _FakeResult:
    def __init__(self, exit_code, output: str):
        self.exit_code = exit_code
        self.output = output.encode()


class _FakeContainer:
    def __init__(self, ping_output: str):
        self._ping_output = ping_output

    def exec_run(self, cmd, privileged=False):
        return _FakeResult(0, self._ping_output)


def test_measure_reachability_parses_healthy_ping():
    twin = DigitalTwin()
    result = twin.measure_reachability(_FakeContainer(SAMPLE_PING_OK))
    assert result["reachable"] is True
    assert result["packet_loss_pct"] == 0.0
    assert abs(result["avg_rtt_ms"] - 0.124) < 1e-6


def test_measure_reachability_parses_degraded_ping():
    twin = DigitalTwin()
    result = twin.measure_reachability(_FakeContainer(SAMPLE_PING_DEGRADED))
    assert result["reachable"] is True  # 60% loss, still partially reachable
    assert result["packet_loss_pct"] == 60.0
    assert abs(result["avg_rtt_ms"] - 56.630) < 1e-6


def test_measure_reachability_handles_total_loss():
    twin = DigitalTwin()
    no_match_output = "ping: bad address 'twin-branch'\n"
    result = twin.measure_reachability(_FakeContainer(no_match_output))
    assert result["reachable"] is False
    assert result["packet_loss_pct"] == 100.0
    assert result["avg_rtt_ms"] is None


if __name__ == "__main__":
    test_measure_reachability_parses_healthy_ping()
    test_measure_reachability_parses_degraded_ping()
    test_measure_reachability_handles_total_loss()
    print("All Phase 4 sandbox parsing tests passed.")
