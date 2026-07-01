"""
Offline LLM NOC Copilot — Trinetra Ops, Phase 3.

Wraps a local Ollama model and simulates the "collaborative agentic workflow"
with two lightweight personas run sequentially:

  1. Traffic Analyst   — reads the Phase-2 analysis block, explains the anomaly
                         in plain English, proposes a remediation.
  2. Security Validator — reviews the proposed fix against a security baseline
                         and approves or flags concerns.

This is a simplified stand-in for the full LangGraph/CrewAI multi-agent council:
two sequential prompts instead of a stateful graph, which is enough to sell the
"agents debating" narrative in the demo without the orchestration overhead.

Everything runs through a local Ollama daemon (http://localhost:11434) — no
outbound network calls, consistent with the air-gap requirement.
"""

from __future__ import annotations

import os
from collections.abc import Iterator

import ollama

# Override with: set OLLAMA_MODEL=phi3 if hardware-constrained.
MODEL = os.environ.get("OLLAMA_MODEL", "llama3.1:8b")

TRAFFIC_ANALYST_SYSTEM = """You are the Traffic Analyst agent inside Trinetra Ops, \
an air-gapped NOC copilot for mission-critical SD-WAN/MPLS networks. You receive a \
structured anomaly report from a predictive engine and must respond ONLY in this \
exact format, nothing else:

PREDICTED ISSUE: <one line, what is about to fail>
CONFIDENCE: <Low / Medium / High>
ROOT CAUSE: <one or two sentences, plain English, no jargon a junior operator can't follow>
AFFECTED SCOPE: <which node/link/service is impacted>
RECOMMENDED FIX:
<a short, concrete remediation — e.g. reroute traffic, adjust QoS policy, increase \
buffer, fail over to backup tunnel. Include a brief config-style snippet if relevant.>

Be concise. Do not repeat the raw numbers back verbatim — interpret them."""

SECURITY_VALIDATOR_SYSTEM = """You are the Security Validator agent inside Trinetra \
Ops. You receive a proposed network remediation from the Traffic Analyst and must \
audit it against a security baseline before it can be deployed. Respond ONLY in this \
exact format:

VERDICT: <APPROVED / APPROVED WITH CHANGES / REJECTED>
SECURITY CHECK: <1-2 sentences — does this fix open any ACL holes, expose a default \
route, weaken segmentation, or violate least-privilege? If clean, say so.>
FINAL RECOMMENDATION: <the fix to deploy, as you approved it — copy the Traffic \
Analyst's fix verbatim if APPROVED, or state your modification if APPROVED WITH \
CHANGES.>

Be concise. If genuinely no concerns, approve without inventing problems."""


def build_context(frame: dict) -> str:
    """Turn a Phase-2 enriched telemetry frame into LLM-readable context."""
    from telemetry import SCENARIOS
    analysis = frame.get("analysis", {})
    metrics  = frame.get("metrics", {})
    tti      = analysis.get("time_to_impact")
    culprits = analysis.get("contributing_metrics", [])
    scenario = frame.get("scenario", "congestion")
    scenario_meta = SCENARIOS.get(scenario, {})

    lines = [
        f"Node: {frame.get('node', 'unknown')}",
        f"Fault scenario: {scenario_meta.get('label', scenario)}",
        f"Scenario description: {scenario_meta.get('description', '')}",
        f"Severity: {analysis.get('severity', 'unknown')}",
        f"Anomaly flagged: {analysis.get('is_anomaly', False)}",
        "",
        "Current metrics:",
    ]
    for name, value in metrics.items():
        lines.append(f"  - {name}: {value}")

    if tti:
        lines.append("")
        lines.append(f"Time-to-impact: {tti['seconds']}s until {tti['metric']} breaches its SLA limit")

    if culprits:
        lines.append("")
        lines.append("Top contributing signals (z-score = std deviations from baseline):")
        for c in culprits:
            lines.append(f"  - {c['metric']}: z={c['z']}")

    return "\n".join(lines)


def _chat_stream(system: str, user: str) -> Iterator[str]:
    """Stream tokens from the local Ollama model for one chat turn."""
    stream = ollama.chat(
        model=MODEL,
        messages=[
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
        stream=True,
    )
    for chunk in stream:
        token = chunk.get("message", {}).get("content", "")
        if token:
            yield token


def run_council(frame: dict) -> Iterator[str]:
    """
    Run the two-agent council on a telemetry frame, yielding text chunks
    formatted for direct display in the React center panel (Phase 5).

    Yields role-tagged chunks: "[TRAFFIC ANALYST]\\n...", then
    "\\n\\n[SECURITY VALIDATOR]\\n...".
    """
    context = build_context(frame)

    yield "[TRAFFIC ANALYST]\n"
    traffic_reply = ""
    for token in _chat_stream(TRAFFIC_ANALYST_SYSTEM, context):
        traffic_reply += token
        yield token

    yield "\n\n[SECURITY VALIDATOR]\n"
    validator_prompt = (
        f"Anomaly context:\n{context}\n\n"
        f"Traffic Analyst's proposed fix:\n{traffic_reply}"
    )
    for token in _chat_stream(SECURITY_VALIDATOR_SYSTEM, validator_prompt):
        yield token


def is_ollama_available() -> bool:
    """Check the local Ollama daemon is up and the model is pulled."""
    try:
        models = ollama.list().get("models", [])
        names = {m.get("model", m.get("name", "")) for m in models}
        return any(MODEL in n for n in names)
    except Exception:
        return False
