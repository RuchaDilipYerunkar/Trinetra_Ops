import { useEffect, useRef } from "react";

/**
 * Honest, minimal topology: a single hub-spoke link, matching what the
 * backend actually simulates (telemetry.py) and what the digital twin
 * actually models (sandbox.py: trinetra-twin-hub <-> trinetra-twin-branch).
 * No fabricated multi-node mesh.
 */
export default function TopologyCanvas({ node, mode }) {
  const canvasRef = useRef(null);
  const phaseRef = useRef(0);
  const rafRef = useRef(null);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext("2d");

    function resize() {
      const rect = canvas.getBoundingClientRect();
      const dpr = window.devicePixelRatio || 1;
      canvas.width = rect.width * dpr;
      canvas.height = 220 * dpr;
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    }

    function draw() {
      const w = canvas.getBoundingClientRect().width;
      const h = 220;
      ctx.clearRect(0, 0, w, h);

      ctx.strokeStyle = "rgba(28,37,48,0.5)";
      ctx.lineWidth = 1;
      for (let gx = 0; gx < w; gx += 24) {
        ctx.beginPath(); ctx.moveTo(gx, 0); ctx.lineTo(gx, h); ctx.stroke();
      }
      for (let gy = 0; gy < h; gy += 24) {
        ctx.beginPath(); ctx.moveTo(0, gy); ctx.lineTo(w, gy); ctx.stroke();
      }

      const hub = { x: w * 0.3, y: h * 0.5 };
      const branch = { x: w * 0.7, y: h * 0.5 };

      const linkColor =
        mode === "alert" ? "#FF4B4B" :
        mode === "twin" ? "#5EA8E8" :
        mode === "resolved" ? "#3DDC97" : "#3DDC97";

      ctx.beginPath();
      ctx.moveTo(hub.x, hub.y);
      ctx.lineTo(branch.x, branch.y);
      ctx.strokeStyle = mode === "alert" ? linkColor : "rgba(61,220,151,0.4)";
      ctx.lineWidth = mode === "alert" ? 2.5 : 1.6;
      if (mode === "twin") {
        ctx.strokeStyle = "rgba(94,168,232,0.6)";
      }
      ctx.stroke();

      const t = (phaseRef.current % 100) / 100;
      const px = hub.x + (branch.x - hub.x) * t;
      const py = hub.y + (branch.y - hub.y) * t;
      ctx.beginPath();
      ctx.arc(px, py, 2, 0, Math.PI * 2);
      ctx.fillStyle = linkColor;
      ctx.fill();

      [
        { p: hub, label: node || "HUB-01" },
        { p: branch, label: "BRANCH (twin)" },
      ].forEach(({ p, label }) => {
        const r = 8;
        if (mode === "alert") {
          const pr = r + 4 + Math.sin(phaseRef.current * 0.15) * 3;
          ctx.beginPath();
          ctx.arc(p.x, p.y, pr, 0, Math.PI * 2);
          ctx.strokeStyle = "rgba(255,75,75,0.5)";
          ctx.lineWidth = 1;
          ctx.stroke();
        }
        ctx.beginPath();
        ctx.arc(p.x, p.y, r, 0, Math.PI * 2);
        ctx.fillStyle = "#0B0F14";
        ctx.fill();
        ctx.lineWidth = 1.5;
        ctx.strokeStyle = linkColor;
        ctx.stroke();
        ctx.beginPath();
        ctx.arc(p.x, p.y, r - 3, 0, Math.PI * 2);
        ctx.fillStyle = linkColor;
        ctx.fill();

        ctx.font = "10px JetBrains Mono";
        ctx.fillStyle = "rgba(139,151,163,0.9)";
        ctx.textAlign = "center";
        ctx.fillText(label, p.x, p.y + r + 16);
      });
    }

    resize();
    draw();
    function loop() {
      phaseRef.current += 1;
      draw();
      rafRef.current = requestAnimationFrame(loop);
    }
    rafRef.current = requestAnimationFrame(loop);

    const onResize = () => { resize(); draw(); };
    window.addEventListener("resize", onResize);
    return () => {
      cancelAnimationFrame(rafRef.current);
      window.removeEventListener("resize", onResize);
    };
  }, [node, mode]);

  const title =
    mode === "alert" ? "Hub-Spoke Link — Anomaly Detected" :
    mode === "twin" ? "Digital Twin — Simulated Topology" :
    mode === "resolved" ? "Hub-Spoke Link — Fix Deployed, Nominal" :
    "Hub-Spoke Link — Live Feed";

  return (
    <div className="topo-wrap">
      <div className="topo-title">
        <span>{title}</span>
        <span className={"topo-mode" + (mode === "twin" ? " twin" : "")}>
          {mode === "twin" ? "TWIN SANDBOX" : "LIVE"}
        </span>
      </div>
      <canvas ref={canvasRef} style={{ display: "block", width: "100%" }} />
    </div>
  );
}
