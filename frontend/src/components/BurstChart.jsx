import { useEffect, useRef } from "react";

/**
 * Plots the last ~60 samples of a chosen metric (real telemetry history,
 * not simulated). Turns red while the network is in an alert state.
 */
export default function BurstChart({ history, metricKey, isAlert }) {
  const canvasRef = useRef(null);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext("2d");
    const w = canvas.width;
    const h = canvas.height;
    ctx.clearRect(0, 0, w, h);

    const data = history.length ? history.map((f) => f.metrics[metricKey]) : [0];
    const max = Math.max(0.5, ...data);
    const stepX = data.length > 1 ? w / (data.length - 1) : w;

    ctx.strokeStyle = "rgba(28,37,48,0.6)";
    ctx.lineWidth = 1;
    [0.25, 0.5, 0.75].forEach((f) => {
      ctx.beginPath();
      ctx.moveTo(0, h * f);
      ctx.lineTo(w, h * f);
      ctx.stroke();
    });

    ctx.beginPath();
    data.forEach((v, i) => {
      const x = i * stepX;
      const y = h - (v / max) * h * 0.9 - 4;
      if (i === 0) ctx.moveTo(x, y);
      else ctx.lineTo(x, y);
    });
    ctx.strokeStyle = isAlert ? "#FF4B4B" : "#3DDC97";
    ctx.lineWidth = 1.5;
    ctx.stroke();

    ctx.lineTo(w, h);
    ctx.lineTo(0, h);
    ctx.closePath();
    ctx.fillStyle = isAlert ? "rgba(255,75,75,0.08)" : "rgba(61,220,151,0.08)";
    ctx.fill();
  }, [history, metricKey, isAlert]);

  return (
    <div className="chart-block">
      <div className="chart-title">Latency Trace (last {history.length} samples)</div>
      <div className="chart-canvas-wrap">
        <canvas ref={canvasRef} width={272} height={90} />
      </div>
    </div>
  );
}
