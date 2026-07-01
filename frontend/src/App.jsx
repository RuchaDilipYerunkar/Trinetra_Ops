import { useEffect, useRef, useState } from "react";
import TopBar from "./components/TopBar.jsx";
import LeftPane from "./components/LeftPane.jsx";
import CenterPane from "./components/CenterPane.jsx";
import RightPane from "./components/RightPane.jsx";
import StatusBar from "./components/StatusBar.jsx";
import {
  connectTelemetry,
  fetchSlaConfig,
  triggerScenario,
  streamCopilotAnalysis,
  validateSandbox,
} from "./api.js";
import {
  parseCouncilText,
  extractVerdict,
  extractFinalRecommendation,
  extractRecommendedFix,
} from "./councilParser.js";

const HISTORY_LIMIT = 60;
const DEMO_DURATION_S = 120.0;

const SCENARIO_LABELS = {
  congestion:   "S1 Congestion",
  bgp_flap:     "S2 BGP Flap",
  mpls_failure: "S3 MPLS Fail",
  policy_drift: "S4 Policy Drift",
};

export default function App() {
  const [wsConnected, setWsConnected] = useState(false);
  const [frame, setFrame] = useState(null);
  const [history, setHistory] = useState([]);
  const [slaConfig, setSlaConfig] = useState(null);

  const [mode, setMode] = useState("steady");
  const [selectedScenario, setSelectedScenario] = useState("congestion");
  const [council, setCouncil] = useState({
    trafficState: "idle",
    trafficMsg: "Awaiting anomaly trigger…",
    securityState: "idle",
    securityMsg: "Standing by.",
  });
  const [twinLog, setTwinLog] = useState([]);
  const [twinStatus, setTwinStatus] = useState("IDLE");
  const [risk, setRisk] = useState({ severity: null, node: null, cause: null, sla: null, consensus: null });
  const [patchText, setPatchText] = useState(null);
  const [deployState, setDeployState] = useState("idle");
  const [incidentLog, setIncidentLog] = useState([]);

  const wsRef = useRef(null);

  useEffect(() => {
    fetchSlaConfig().then(setSlaConfig).catch(() => {});
    wsRef.current = connectTelemetry(
      (f) => {
        setFrame(f);
        setHistory((prev) => {
          const next = [...prev, f];
          return next.length > HISTORY_LIMIT ? next.slice(next.length - HISTORY_LIMIT) : next;
        });
      },
      () => setWsConnected(true),
      () => setWsConnected(false)
    );
    return () => wsRef.current?.close();
  }, []);

  useEffect(() => {
    if (mode === "steady" || !frame?.analysis) return;
    const a = frame.analysis;
    const topCause = a.contributing_metrics?.[0];
    setRisk((prev) => ({
      ...prev,
      severity: severityLabel(a.severity),
      node: frame.node,
      cause: topCause ? `${topCause.metric} deviation (z=${topCause.z})` : prev.cause,
      sla: a.time_to_impact ? `${a.time_to_impact.metric} — predicted breach` : prev.sla,
    }));
  }, [frame, mode]);

  async function handleTrigger() {
    setMode("alert");
    setDeployState("idle");
    setPatchText(null);
    setTwinLog([]);
    setTwinStatus("IDLE");
    setCouncil({
      trafficState: "idle",
      trafficMsg: "Anomaly detected — preparing council analysis…",
      securityState: "idle",
      securityMsg: "Standing by.",
    });

    await triggerScenario(selectedScenario, DEMO_DURATION_S);
    await wait(1600);
    runCouncil();
  }

  async function runCouncil() {
    setMode("council");
    setCouncil({
      trafficState: "active",
      trafficMsg: "Contacting local LLM (Llama-3.1:8B) — generating analysis…",
      securityState: "idle",
      securityMsg: "Standing by.",
    });

    let sawSecurity = false;
    try {
      const full = await streamCopilotAnalysis((_chunk, accumulated) => {
        const { traffic, security } = parseCouncilText(accumulated);
        if (security && !sawSecurity) {
          sawSecurity = true;
          setCouncil({
            trafficState: "done",
            trafficMsg: traffic,
            securityState: "active",
            securityMsg: security,
          });
        } else if (sawSecurity) {
          setCouncil((prev) => ({ ...prev, securityMsg: security }));
        } else {
          setCouncil((prev) => ({ ...prev, trafficMsg: traffic }));
        }
        const fix = extractRecommendedFix(traffic);
        if (fix) setPatchText(fix);
      });

      const { traffic, security } = parseCouncilText(full);
      setCouncil({
        trafficState: "done",
        trafficMsg: traffic,
        securityState: "done",
        securityMsg: security,
      });

      const verdict = extractVerdict(security);
      const finalRec = extractFinalRecommendation(security);
      if (finalRec) setPatchText(finalRec);
      setRisk((prev) => ({ ...prev, consensus: verdict ?? "UNKNOWN" }));

      await wait(500);
      runTwinValidation(verdict ?? "UNKNOWN");
    } catch (err) {
      setCouncil((prev) => ({
        ...prev,
        trafficState: "done",
        securityState: "done",
        securityMsg: `Error: ${err.message}`,
      }));
    }
  }

  async function runTwinValidation(councilVerdict = "—") {
    setMode("twin");
    setTwinStatus("RUNNING");
    setTwinLog([
      { text: "$ digital-twin deploy --topo trinetra-twin.yml", cls: "dim" },
      { text: "  spinning up hub/branch containers...", cls: "dim" },
      { text: "  reproducing measured degradation via tc netem...", cls: "dim" },
    ]);

    const ts = new Date().toLocaleTimeString("en-GB", {
      hour: "2-digit", minute: "2-digit", second: "2-digit",
    });
    const scenarioLabel = SCENARIO_LABELS[selectedScenario] ?? selectedScenario;

    try {
      const report = await validateSandbox();
      const lines = [
        { text: "$ digital-twin deploy --topo trinetra-twin.yml", cls: "dim" },
        { text: "  spinning up hub/branch containers...", cls: "dim" },
        { text: "  reproducing measured degradation via tc netem...", cls: "dim" },
        {
          text: `  before fix: reachable=${report.before_fix.reachable} loss=${report.before_fix.packet_loss_pct}% rtt=${report.before_fix.avg_rtt_ms ?? "—"}ms`,
          cls: "dim",
        },
        { text: "  applying fix (clearing impairment)...", cls: "dim" },
        {
          text: `  after fix:  reachable=${report.after_fix.reachable} loss=${report.after_fix.packet_loss_pct}% rtt=${report.after_fix.avg_rtt_ms ?? "—"}ms`,
          cls: report.checks.reachability_restored ? "pass" : "fail",
        },
        {
          text: `✓ verdict: ${report.verdict} — reachability_restored=${report.checks.reachability_restored}, loss_improved=${report.checks.packet_loss_improved}, latency_improved=${report.checks.latency_improved}`,
          cls: report.verdict === "PASS" ? "pass" : "fail",
        },
      ];
      setTwinLog(lines);
      setTwinStatus(report.verdict === "PASS" ? "VALIDATED" : "FAILED");
      if (report.verdict === "PASS") setDeployState("ready");

      setIncidentLog((prev) => [{
        id: Date.now(), ts, scenario: scenarioLabel,
        councilVerdict, twinVerdict: report.verdict,
      }, ...prev].slice(0, 8));
    } catch (err) {
      setTwinLog((prev) => [...prev, { text: `Error: ${err.message}`, cls: "fail" }]);
      setTwinStatus("FAILED");
      setIncidentLog((prev) => [{
        id: Date.now(), ts, scenario: scenarioLabel,
        councilVerdict, twinVerdict: "FAIL",
      }, ...prev].slice(0, 8));
    }
  }

  async function handleDeploy() {
    setDeployState("deploying");
    await wait(900);
    setMode("resolved");
    setDeployState("done");
  }

  function handleReset() {
    setMode("steady");
    setCouncil({
      trafficState: "idle",
      trafficMsg: "Awaiting anomaly trigger…",
      securityState: "idle",
      securityMsg: "Standing by.",
    });
    setTwinLog([]);
    setTwinStatus("IDLE");
    setRisk({ severity: null, node: null, cause: null, sla: null, consensus: null });
    setPatchText(null);
    setDeployState("idle");
  }

  const triggerDisabled = mode !== "steady" && mode !== "resolved";
  const resetDisabled = mode === "steady";
  const healthScore = calcHealthScore(frame);

  return (
    <div className="app">
      <TopBar wsConnected={wsConnected} />
      <div className="main">
        <LeftPane frame={frame} history={history} slaConfig={slaConfig} mode={mode} healthScore={healthScore} />
        <CenterPane
          frame={frame}
          mode={mode}
          onTrigger={handleTrigger}
          onReset={handleReset}
          triggerDisabled={triggerDisabled}
          resetDisabled={resetDisabled}
          selectedScenario={selectedScenario}
          onScenarioChange={setSelectedScenario}
          council={council}
          twinLog={twinLog}
          twinStatus={twinStatus}
        />
        <RightPane
          mode={mode}
          risk={risk}
          patchText={patchText}
          deployState={deployState}
          onDeploy={handleDeploy}
          incidentLog={incidentLog}
        />
      </div>
      <StatusBar mode={mode} />
    </div>
  );
}

function severityLabel(severity) {
  const map = {
    critical: "P1 — CRITICAL",
    high: "P1 — HIGH",
    elevated: "P2 — ELEVATED",
    normal: "NORMAL",
  };
  return map[severity] ?? severity;
}

function calcHealthScore(frame) {
  if (!frame?.analysis) return 100;
  const { severity, score } = frame.analysis;
  const base = severity === "critical" ? 8
             : severity === "high"     ? 28
             : severity === "elevated" ? 58
             : 90;
  const nudge = Math.round(Math.min(Math.max((score ?? 0) * 35, -10), 10));
  return Math.min(100, Math.max(0, base + nudge));
}

function wait(ms) {
  return new Promise((r) => setTimeout(r, ms));
}
