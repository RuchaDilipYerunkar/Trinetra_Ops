const API_BASE = "http://127.0.0.1:8000";
const WS_URL = "ws://127.0.0.1:8000/ws/telemetry";

export function connectTelemetry(onFrame, onOpen, onClose) {
  const ws = new WebSocket(WS_URL);
  ws.onopen = () => onOpen?.();
  ws.onmessage = (evt) => {
    try {
      onFrame(JSON.parse(evt.data));
    } catch {
      /* ignore malformed frame */
    }
  };
  ws.onclose = () => onClose?.();
  return ws;
}

export async function fetchSlaConfig() {
  const res = await fetch(`${API_BASE}/sla`);
  return res.json();
}

export async function triggerMicroburst(durationS = 120.0) {
  const res = await fetch(`${API_BASE}/trigger/microburst`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ duration_s: durationS }),
  });
  return res.json();
}

export async function triggerScenario(scenario, durationS = 120.0) {
  const res = await fetch(`${API_BASE}/trigger/scenario`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ scenario, duration_s: durationS }),
  });
  if (!res.ok) {
    const body = await res.json().catch(() => ({}));
    throw new Error(body.detail || "Scenario trigger failed");
  }
  return res.json();
}

export async function fetchScenarios() {
  const res = await fetch(`${API_BASE}/scenarios`);
  return res.json();
}

export async function fetchCopilotStatus() {
  const res = await fetch(`${API_BASE}/copilot/status`);
  return res.json();
}

/**
 * Streams the two-agent council's analysis. Calls onChunk(text) as tokens
 * arrive. Resolves with the full accumulated text once the stream ends.
 */
export async function streamCopilotAnalysis(onChunk) {
  const res = await fetch(`${API_BASE}/copilot/analyze`, { method: "POST" });
  if (!res.ok) {
    const body = await res.json().catch(() => ({}));
    throw new Error(body.detail || `Copilot request failed (${res.status})`);
  }
  const reader = res.body.getReader();
  const decoder = new TextDecoder();
  let full = "";
  while (true) {
    const { done, value } = await reader.read();
    if (done) break;
    const text = decoder.decode(value, { stream: true });
    full += text;
    onChunk(text, full);
  }
  return full;
}

export async function fetchSandboxStatus() {
  const res = await fetch(`${API_BASE}/sandbox/status`);
  return res.json();
}

export async function validateSandbox() {
  const res = await fetch(`${API_BASE}/sandbox/validate`, { method: "POST" });
  if (!res.ok) {
    const body = await res.json().catch(() => ({}));
    throw new Error(body.detail || `Sandbox validation failed (${res.status})`);
  }
  return res.json();
}
