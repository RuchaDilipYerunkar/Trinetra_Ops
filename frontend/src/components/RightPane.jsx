export default function RightPane({ mode, risk, patchText, deployState, onDeploy, incidentLog }) {
  const tagLabel =
    mode === "alert" || mode === "council" ? "TRIAGE" :
    mode === "twin" ? "READY" :
    "STANDBY";
  const tagColor =
    tagLabel === "TRIAGE" ? "var(--amber)" :
    tagLabel === "READY" ? "var(--green)" :
    "var(--text-dim)";

  return (
    <div className="pane" id="pane-right">
      <div className="pane-header">
        <span>Risk &amp; Remediation</span>
        <span style={{ color: tagColor }}>{tagLabel}</span>
      </div>

      <div className="risk-card">
        <div className="risk-card-title">Operational Risk Report</div>
        <div className="risk-card-body">
          <RiskRow k="Severity" v={risk.severity} cls={severityClass(risk.severity)} />
          <RiskRow k="Affected Node" v={risk.node} />
          <RiskRow k="Predicted Cause" v={risk.cause} />
          <RiskRow k="SLA Clause" v={risk.sla} />
          <RiskRow k="Council Consensus" v={risk.consensus} cls={consensusClass(risk.consensus)} />
        </div>
      </div>

      <IncidentLog log={incidentLog} />

      <div className="patch-block">
        <div className="patch-title">Recommended Fix — Traffic Analyst Output</div>
        <div className="patch-body">
          {patchText ? patchText : <div className="patch-empty">No patch generated yet.</div>}
        </div>
      </div>

      <div className="deploy-bar">
        <button
          className={"btn-deploy" + (deployState === "ready" ? " ready" : "") + (deployState === "done" ? " done" : "")}
          disabled={deployState !== "ready"}
          onClick={onDeploy}
        >
          {deployState === "deploying" ? "Deploying…" : deployState === "done" ? "Fix Deployed ✓" : "Deploy Fix"}
        </button>
      </div>
    </div>
  );
}

function IncidentLog({ log }) {
  return (
    <div className="incident-log">
      <div className="incident-log-title">
        <span>Incident History</span>
        {log?.length > 0 && <span className="incident-count">{log.length}</span>}
      </div>
      {!log?.length ? (
        <div className="incident-empty">No incidents recorded this session.</div>
      ) : (
        <div className="incident-table">
          <div className="incident-thead">
            <span>Time</span>
            <span>Scenario</span>
            <span>Council</span>
            <span>Twin</span>
          </div>
          {log.map((entry) => (
            <div key={entry.id} className="incident-row">
              <span className="ic-time">{entry.ts}</span>
              <span className="ic-scenario">{entry.scenario}</span>
              <span className={"ic-verdict " + verdictCls(entry.councilVerdict)}>
                {shortVerdict(entry.councilVerdict)}
              </span>
              <span className={"ic-twin " + twinCls(entry.twinVerdict)}>
                {entry.twinVerdict ?? "—"}
              </span>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

function RiskRow({ k, v, cls }) {
  return (
    <div className="risk-row">
      <span className="k">{k}</span>
      <span className={"v " + (cls ?? "")}>{v ?? "—"}</span>
    </div>
  );
}

function severityClass(s) {
  if (s === "critical" || s === "P1 — HIGH") return "crit";
  if (s === "high") return "crit";
  if (s === "elevated") return "warn";
  return "";
}

function consensusClass(c) {
  if (!c) return "";
  if (c.startsWith("APPROVED")) return "ok";
  if (c.startsWith("REJECTED")) return "crit";
  return "";
}

function shortVerdict(v) {
  if (!v || v === "—" || v === "UNKNOWN") return "—";
  if (v.startsWith("APPROVED WITH")) return "APPR*";
  if (v.startsWith("APPROVED")) return "APPR";
  if (v.startsWith("REJECTED")) return "REJECT";
  return v.substring(0, 6);
}

function verdictCls(v) {
  if (!v) return "";
  if (v.startsWith("APPROVED WITH")) return "warn";
  if (v.startsWith("APPROVED")) return "ok";
  if (v.startsWith("REJECTED")) return "crit";
  return "";
}

function twinCls(v) {
  if (v === "PASS") return "pass";
  if (v === "FAIL") return "fail";
  return "";
}
