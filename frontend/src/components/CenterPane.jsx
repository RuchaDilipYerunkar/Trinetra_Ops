import { useEffect, useRef } from "react";
import TopologyCanvas from "./TopologyCanvas.jsx";

const SCENARIO_LABELS = {
  congestion:    "S1 — Congestion",
  bgp_flap:      "S2 — BGP Flap",
  mpls_failure:  "S3 — MPLS Failure",
  policy_drift:  "S4 — Policy Drift",
};

export default function CenterPane({
  frame,
  mode,
  onTrigger,
  onReset,
  triggerDisabled,
  resetDisabled,
  selectedScenario,
  onScenarioChange,
  council,
  twinLog,
  twinStatus,
}) {
  const node = frame?.node;

  return (
    <div className="pane" id="pane-center" style={{ borderRight: "1px solid var(--line)" }}>
      <div className="pane-header">
        <span>Network Topology &amp; Digital Twin</span>
        <span style={{ color: mode === "alert" ? "var(--red)" : "var(--green)" }}>
          {mode === "alert" ? "ANOMALY" : "LIVE"}
        </span>
      </div>

      <TopologyCanvas node={node} mode={mode} />

      <div className="scenario-label">Select Fault Scenario</div>
      <div className="scenario-bar">
        {Object.entries(SCENARIO_LABELS).map(([id, label]) => (
          <button
            key={id}
            className={"btn-scenario" + (selectedScenario === id ? " active" : "")}
            disabled={triggerDisabled}
            onClick={() => onScenarioChange(id)}
          >
            {label}
          </button>
        ))}
      </div>

      <div className="trigger-bar">
        <button className="btn primary" disabled={triggerDisabled} onClick={onTrigger}>
          Trigger Incident Simulation
        </button>
        <button className="btn" disabled={resetDisabled} onClick={onReset}>
          Reset
        </button>
      </div>

      <div className="council">
        <div className="council-title">Localized AI Council — Ollama / Llama-3.1:8B</div>
        <AgentRow
          icon="TA"
          name="Traffic Analyst Agent"
          state={council.trafficState}
          msg={council.trafficMsg}
        />
        <AgentRow
          icon="SV"
          name="Security Validator Agent"
          state={council.securityState}
          msg={council.securityMsg}
        />
      </div>

      <div className="twin-log">
        <div className="twin-log-title">
          <span>Digital Twin — Docker Sandbox</span>
          <span style={{ color: twinStatusColor(twinStatus) }}>{twinStatus}</span>
        </div>
        <div className="twin-log-body">
          {twinLog.length === 0
            ? <span className="ln dim">No simulation queued.</span>
            : twinLog.map((line, i) => (
                <span key={i} className={"ln " + line.cls}>{line.text}</span>
              ))
          }
        </div>
      </div>
    </div>
  );
}

function AgentRow({ icon, name, state, msg }) {
  const bodyRef = useRef(null);

  useEffect(() => {
    if (state === "active" && bodyRef.current) {
      bodyRef.current.scrollTop = bodyRef.current.scrollHeight;
    }
  }, [msg, state]);

  const rowClass = "agent-row" +
    (state === "active" ? " active" : state === "done" ? " done" : "");

  return (
    <div className={rowClass}>
      <div className="agent-icon">{icon}</div>
      <div className="agent-body">
        <div className="agent-name">{name}</div>
        <div className="agent-msg" ref={bodyRef}>
          {msg || (state === "idle" ? defaultMsg(icon) : "")}
          {state === "active" && <span className="cursor" />}
        </div>
      </div>
    </div>
  );
}

function defaultMsg(icon) {
  return icon === "TA" ? "Awaiting anomaly trigger…" : "Standing by.";
}

function twinStatusColor(status) {
  if (status === "RUNNING") return "var(--amber)";
  if (status === "VALIDATED") return "var(--green)";
  if (status === "FAILED") return "var(--red)";
  return "var(--text-dim)";
}
