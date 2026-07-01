# Phase 4 Report — Digital Twin Sandbox

**Status:** ✅ Complete
**Date:** 2026-06-30

## Objective
Stand in for the full Containerlab + Batfish digital twin with a lightweight,
genuinely-functional version: two Docker containers reproduce the *actual*
measured network degradation, confirm it's real via `ping`, apply the fix,
and confirm restoration — a real before/after test, not a fabricated report.

## What was built

| File | Purpose |
|---|---|
| `sandbox/Dockerfile` | Minimal Alpine image: iproute2 (tc), iputils (ping) |
| `backend/sandbox.py` | `DigitalTwin` — topology setup, impairment, measurement, orchestration |
| `tests/test_sandbox.py` | Unit tests for ping-output parsing (no Docker needed) |
| `tests/smoke_sandbox.py` | Live end-to-end test against real Docker containers |

## API contract (consumed by Phase 5 & 6)

| Endpoint | Method | Purpose |
|---|---|---|
| `/sandbox/status` | GET | `{"docker_available": bool}` |
| `/sandbox/validate` | POST | Runs the full twin validation, returns the report below |

### Validation report schema
```json
{
  "verdict": "PASS | FAIL",
  "before_fix": {"reachable": true, "packet_loss_pct": 20.0, "avg_rtt_ms": 71.8},
  "after_fix":  {"reachable": true, "packet_loss_pct": 0.0,  "avg_rtt_ms": 0.09},
  "checks": {
    "reachability_restored": true,
    "packet_loss_improved": true,
    "latency_improved": true
  },
  "note": "honest scope disclaimer — see below"
}
```

## How it actually works
1. Two containers (`trinetra-twin-hub`, `trinetra-twin-branch`) on an isolated
   Docker bridge network, resolving each other by container name via Docker's
   embedded DNS.
2. The hub's live `latency_ms` / `packet_loss_pct` from telemetry are applied
   to its `eth0` via `tc qdisc replace ... netem delay <x>ms loss <y>%`.
3. `ping -c 5` from hub → branch measures the **actually degraded** link.
4. `tc qdisc del` clears the impairment (= "the fix").
5. `ping` again confirms real restoration.

This is a genuine measurement, not a canned response — verified by directly
exec'ing into the containers and observing real `tc qdisc show` / `ping`
output during debugging (see bugs below).

## Bugs found and fixed during verification
The first smoke-test run **looked like it passed** (`PASS`, `before_fix`
0% loss) but the numbers were suspicious — investigated rather than trusted:

1. **Wrong interface impaired.** The container had ended up with `eth0` on
   Docker's default bridge and `eth1` on our custom twin network (attach
   defaulted, then `.connect()` added a second interface). `tc` was run on
   `eth0` while ping traffic went out `eth1` — completely unaffected. Fixed
   by attaching directly to the custom network as the sole interface, so
   impairment and traffic share `eth0`.
2. **RTT regex never matched.** The image's `ping` (iputils, not busybox)
   prints `rtt min/avg/max/mdev = ...`, but the regex was written for
   busybox's `round-trip min/avg/max = ...`. Fixed to match both forms.

After both fixes, re-verified: `before_fix` 20% loss / 71.8ms RTT (real
impairment), `after_fix` 0% loss / 0.09ms RTT (real restoration).

## Honest scoping
The report explicitly does **not** claim routing-loop or ACL-hole proofs —
that's real Batfish's job and out of scope for this prototype. It only
reports what is actually measured: reachability and link-quality, restored.
This is stated in the `note` field of every response.

## Verification
- **Unit tests**: ping-output parsing for healthy/degraded/unreachable cases — **all passing**
- **Live smoke test**: real Docker containers, real `tc netem` impairment,
  real `ping` measurement, bugs found and fixed via direct container
  debugging — **PASS**, with internally consistent before/after numbers

## What Phase 5/6 consume
The React dashboard calls `POST /sandbox/validate` for "Digital Twin
Confirmation" (demo beat 5), displaying the before/after reachability and
the verdict before the operator can click "Deploy Fix".

## Run instructions
```bash
# Requires Docker Desktop running.
cd backend && python -c "from sandbox import twin; twin.ensure_topology()"
python tests/smoke_sandbox.py
```
