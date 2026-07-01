import BurstChart from "./BurstChart.jsx";

function fmtCountdown(seconds) {
  if (seconds == null) return "— : — : —";
  const s = Math.max(0, Math.round(seconds));
  const hh = String(Math.floor(s / 3600)).padStart(2, "0");
  const mm = String(Math.floor((s % 3600) / 60)).padStart(2, "0");
  const ss = String(s % 60).padStart(2, "0");
  return `${hh}:${mm}:${ss}`;
}

function metricClass(value, limit, direction, isContributing) {
  if (limit == null) return "";
  const breached = direction === "above" ? value >= limit : value <= limit;
  if (breached) return "red";
  if (isContributing) return "amber";
  return "green";
}

function HealthGauge({ score }) {
  const r = 68;
  const cx = 100, cy = 100;
  const C = 2 * Math.PI * r;
  const HALF = Math.PI * r;
  const fill = (score / 100) * HALF;
  const color = score >= 75 ? "var(--green)" : score >= 45 ? "var(--amber)" : "var(--red)";
  const label = score >= 75 ? "HEALTHY" : score >= 45 ? "DEGRADED" : "CRITICAL";

  return (
    <div className="health-gauge">
      <svg viewBox="15 22 170 82" xmlns="http://www.w3.org/2000/svg">
        {/* Track */}
        <circle
          cx={cx} cy={cy} r={r}
          fill="none" stroke="var(--line)" strokeWidth="10"
          strokeDasharray={`${HALF} ${C}`}
          transform={`rotate(180 ${cx} ${cy})`}
        />
        {/* Value */}
        <circle
          cx={cx} cy={cy} r={r}
          fill="none" stroke={color} strokeWidth="10"
          strokeLinecap="round"
          strokeDasharray={`${fill} ${C}`}
          transform={`rotate(180 ${cx} ${cy})`}
          style={{ transition: "stroke-dasharray 0.6s ease, stroke 0.5s ease" }}
        />
        {/* Score */}
        <text
          x={cx} y="97"
          textAnchor="middle"
          fill={color}
          fontSize="30"
          fontFamily="'JetBrains Mono', monospace"
          fontWeight="700"
          style={{ transition: "fill 0.5s ease" }}
        >
          {score}
        </text>
      </svg>
      <div className="health-label" style={{ color }}>{label}</div>
      <div className="health-sub">Network Health Score</div>
    </div>
  );
}

export default function LeftPane({ frame, history, slaConfig, mode, healthScore }) {
  const analysis = frame?.analysis;
  const metrics = frame?.metrics ?? {};
  const tti = analysis?.time_to_impact;
  const isAlarm = mode === "alert" || mode === "council" || mode === "twin";

  const contributingSet = new Set((analysis?.contributing_metrics ?? []).map((c) => c.metric));

  function cls(key) {
    const cfg = slaConfig?.[key];
    if (!cfg || metrics[key] == null) return "";
    return metricClass(metrics[key], cfg.limit, cfg.direction, contributingSet.has(key));
  }

  const node = frame?.node ?? "HUB-01";
  const nodeStatus =
    analysis?.severity === "critical" ? "crit" :
    analysis?.severity === "high" ? "crit" :
    analysis?.severity === "elevated" ? "warn" : "ok";
  const nodeStatusLabel = { crit: "DEGRADED", warn: "ELEVATED", ok: "OK" }[nodeStatus];

  return (
    <div className="pane" id="pane-left">
      <div className="pane-header">
        <span>Live Telemetry</span>
        <span style={{ color: isAlarm ? "var(--red)" : "var(--green)" }}>
          {isAlarm ? "ALERT" : "NOMINAL"}
        </span>
      </div>

      <HealthGauge score={healthScore ?? 100} />

      <div className={"sla-block" + (tti ? " alarm" : "")}>
        <div className="sla-label">SLA Time-to-Impact</div>
        <div className="sla-value">{fmtCountdown(tti?.seconds)}</div>
        <div className="sla-sub">
          {tti
            ? `Predicted SLA breach — ${tti.metric}, ${node}`
            : "No active degradation trend detected"}
        </div>
      </div>

      <div className="metric-grid">
        <div className="metric">
          <div className="metric-label">Throughput</div>
          <div className={"metric-value " + cls("throughput_mbps")}>
            {metrics.throughput_mbps != null ? metrics.throughput_mbps.toFixed(1) : "—"} Mbps
          </div>
          <div className="metric-delta">SLA floor {slaConfig?.throughput_mbps?.limit ?? "—"} Mbps</div>
        </div>
        <div className="metric">
          <div className="metric-label">Packet Loss</div>
          <div className={"metric-value " + cls("packet_loss_pct")}>
            {metrics.packet_loss_pct != null ? metrics.packet_loss_pct.toFixed(2) : "—"}%
          </div>
          <div className="metric-delta">SLA ceiling {slaConfig?.packet_loss_pct?.limit ?? "—"}%</div>
        </div>
        <div className="metric">
          <div className="metric-label">Jitter</div>
          <div className={"metric-value " + cls("jitter_ms")}>
            {metrics.jitter_ms != null ? metrics.jitter_ms.toFixed(2) : "—"} ms
          </div>
          <div className="metric-delta">SLA ceiling {slaConfig?.jitter_ms?.limit ?? "—"} ms</div>
        </div>
        <div className="metric">
          <div className="metric-label">Interface Util</div>
          <div className={"metric-value " + cls("interface_util_pct")}>
            {metrics.interface_util_pct != null ? metrics.interface_util_pct.toFixed(1) : "—"}%
          </div>
          <div className="metric-delta">SLA ceiling {slaConfig?.interface_util_pct?.limit ?? "—"}%</div>
        </div>
      </div>

      <BurstChart history={history} metricKey="latency_ms" isAlert={isAlarm} />

      <div className="nodelist">
        <div className="nodelist-title">Ground Station Nodes</div>
        <div className="node-row">
          <span className="node-name">{node}</span>
          <span className={"node-status " + nodeStatus}>{nodeStatusLabel}</span>
        </div>
        <div className="node-row">
          <span className="node-name" style={{ color: "var(--text-dim)" }}>
            BRANCH-A / B / DC-CORE
          </span>
          <span className="node-status" style={{ color: "var(--text-dim)" }}>NO DATA</span>
        </div>
      </div>
    </div>
  );
}
