export default function StatusBar({ mode }) {
  const label =
    mode === "alert" ? "ANOMALY DETECTED" :
    mode === "council" ? "AI COUNCIL DELIBERATING" :
    mode === "twin" ? "DIGITAL TWIN VALIDATING" :
    mode === "resolved" ? "FIX DEPLOYED — SYSTEM NOMINAL" :
    "SYSTEM NOMINAL";

  return (
    <div className="statusbar">
      <span>TRINETRA OPS v0.1.0-PROTO &nbsp;|&nbsp; LOCAL INFERENCE: OLLAMA/LLAMA-3.1-8B</span>
      <span>{label}</span>
    </div>
  );
}
