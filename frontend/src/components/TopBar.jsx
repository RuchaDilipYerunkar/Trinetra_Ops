import { useEffect, useState } from "react";

export default function TopBar({ wsConnected }) {
  const [clock, setClock] = useState("");

  useEffect(() => {
    function tick() {
      setClock(new Date().toLocaleTimeString("en-IN", { hour12: false }) + " IST");
    }
    tick();
    const id = setInterval(tick, 1000);
    return () => clearInterval(id);
  }, []);

  return (
    <div className="topbar">
      <div className="brand">
        <div className="brand-mark" />
        <div className="brand-name">
          त्रिनेत्र OPS <span className="hi">SOVEREIGN NETWORK INTELLIGENCE</span>
        </div>
      </div>
      <div className="topbar-meta">
        <div className="meta-item">
          <span className="dot off" />UPLINK: DISCONNECTED
        </div>
        <div className="meta-item">
          <span className="dot ok" />AIR-GAP: ENFORCED
        </div>
        <div className="meta-item">
          <span className={"dot " + (wsConnected ? "ok" : "off")} />
          BACKEND: {wsConnected ? "CONNECTED" : "OFFLINE"}
        </div>
        <div className="meta-item">{clock}</div>
        <div className="meta-item">SITE: ISRO-GS-07</div>
      </div>
    </div>
  );
}
