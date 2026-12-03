import React, { useEffect, useState } from "react";
import { RangeDopplerMap } from "./components/RangeDopplerMap";
import { YardDigitalTwin } from "./components/YardDigitalTwin";

// Vite 5 environment variables: https://v5.vite.dev/guide/env-and-mode
const API_BASE = (import.meta.env.VITE_EDGE_API_URL ?? "http://localhost:8000").replace(/\/+$/, "");
const WS_BASE = API_BASE.replace(/^http/, "ws");

interface TelemetryMetrics {
  isac_on_detections: number;
  isac_off_blind_misses: number;
  avg_reaction_ms: number;
  confirmed_tracks: number;
  reroutes_triggered: number;
  collisions_avoided: number;
  avg_warning_ttc_s: number;
  max_detect_range_m: number;
}

interface TrackItem {
  track_id: number;
  range_m: number;
  velocity_mps: number;
  snr_db: number;
  confirmed?: boolean;
}

interface TrackLogEntry extends TrackItem {
  frame_id: number;
  timestamp: string;
}

interface TelemetrySnapshot {
  frame_id: number;
  mode: string;
  isac_enabled: boolean;
  paused?: boolean;
  agv_step_interval?: number;
  rd_heatmap_db: number[][];
  tracks: TrackItem[];
  fleet: any[];
  static_obstacles: [number, number][];
  dynamic_obstacles: [number, number][];
  alerts: { agv_id: string; distance_m: number; ttc_s: number; action: string }[];
  metrics: TelemetryMetrics;
}

export default function App() {
  const [data, setData] = useState<TelemetrySnapshot | null>(null);
  const [paused, setPaused] = useState(false);
  const [stepInterval, setStepInterval] = useState(8);
  const [trackHistory, setTrackHistory] = useState<TrackLogEntry[]>([]);

  useEffect(() => {
    const ws = new WebSocket(`${WS_BASE}/ws/telemetry`);
    ws.onmessage = (ev) => {
      const snap: TelemetrySnapshot = JSON.parse(ev.data);
      setData(snap);
      if (typeof snap.paused === "boolean") setPaused(snap.paused);
      if (typeof snap.agv_step_interval === "number") setStepInterval(snap.agv_step_interval);
      if (snap.tracks && snap.tracks.length > 0) {
        const ts = new Date().toLocaleTimeString("en-GB", { hour12: false });
        const entries: TrackLogEntry[] = snap.tracks.map((t) => ({
          ...t,
          frame_id: snap.frame_id,
          timestamp: ts,
        }));
        setTrackHistory((prev) => [...entries, ...prev].slice(0, 150));
      }
    };
    return () => ws.close();
  }, []);

  const toggleISAC = async () => {
    if (!data) return;
    await fetch(`${API_BASE}/api/isac/toggle?enabled=${!data.isac_enabled}`, {
      method: "POST",
    });
  };

  const togglePause = async () => {
    const next = !paused;
    setPaused(next);
    await fetch(`${API_BASE}/api/sim/pause?paused=${next}`, { method: "POST" });
  };

  const changeSpeed = async (interval: number) => {
    setStepInterval(interval);
    await fetch(`${API_BASE}/api/sim/speed?step_interval=${interval}`, { method: "POST" });
  };

  const exportLogCSV = async () => {
    let events: any[] = [];
    try {
      const res = await fetch(`${API_BASE}/api/events?limit=200`);
      const json = await res.json();
      events = json.events ?? [];
    } catch {
      events = [];
    }

    const lines: string[] = [];
    lines.push("SECTION,TIMESTAMP,FRAME_OR_AGV,TYPE_OR_TRACK_ID,ISAC_ENABLED,RANGE_OR_DIST_M,VEL_OR_TTC,SNR_OR_DETAIL");

    if (data?.metrics) {
      const km = data.metrics;
      lines.push(
        `KPI_SUMMARY,${new Date().toISOString()},FRAME_${data.frame_id},ALL,${data.isac_enabled},${km.max_detect_range_m},${km.avg_warning_ttc_s},"det=${km.isac_on_detections};miss=${km.isac_off_blind_misses};reroute=${km.reroutes_triggered};avoided=${km.collisions_avoided};latency_ms=${km.avg_reaction_ms}"`
      );
    }

    for (const ev of events) {
      const iso = ev.timestamp ? new Date(ev.timestamp * 1000).toISOString() : "";
      lines.push(
        `SAFETY_EVENT,${iso},${ev.agv_id},${ev.event_type},${Boolean(ev.isac_enabled)},${ev.distance_m ?? ""},${ev.ttc_s ?? ""},"${ev.detail ?? ""}"`
      );
    }

    for (const tr of trackHistory) {
      lines.push(
        `GNN_TRACK,${tr.timestamp},FRAME_${tr.frame_id},Track#${tr.track_id}(${tr.confirmed ? "CONFIRMED" : "TENTATIVE"}),${data?.isac_enabled ?? true},${tr.range_m},${tr.velocity_mps},${tr.snr_db}dB`
      );
    }

    const blob = new Blob(["\uFEFF" + lines.join("\n")], { type: "text/csv;charset=utf-8;" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `5g_isac_edge_log_${new Date().toISOString().replace(/[:.]/g, "-")}.csv`;
    a.click();
    URL.revokeObjectURL(url);
  };

  const m = data?.metrics;

  return (
    <div style={{ padding: 24, maxWidth: 1240, margin: "0 auto" }}>
      <header style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 20, flexWrap: "wrap", gap: 12 }}>
        <div>
          <h1 style={{ margin: 0, fontSize: 24 }}>🚢 5G-ISAC-EDGE — Smart Port Orchestrator</h1>
          <span style={{ color: "#94a3b8", fontSize: 13 }}>
            REV WIC 2026 | Mode: {data?.mode ?? "Connecting..."} | Frame #{data?.frame_id ?? 0} |{" "}
            {paused ? "⏸️ Paused" : "▶️ Running"}
          </span>
        </div>

        <div style={{ display: "flex", gap: 10, alignItems: "center", flexWrap: "wrap" }}>
          <div style={{ display: "flex", background: "#1e293b", borderRadius: 8, padding: 4, gap: 4 }}>
            {[
              { label: "0.5x (Slow)", val: 16 },
              { label: "1x (Normal)", val: 8 },
              { label: "2x (Fast)", val: 4 },
            ].map((opt) => (
              <button
                key={opt.val}
                onClick={() => changeSpeed(opt.val)}
                style={{
                  padding: "6px 10px",
                  borderRadius: 6,
                  border: "none",
                  cursor: "pointer",
                  fontSize: 12,
                  fontWeight: 600,
                  background: stepInterval === opt.val ? "#38bdf8" : "transparent",
                  color: stepInterval === opt.val ? "#0b1120" : "#cbd5e1",
                }}
              >
                {opt.label}
              </button>
            ))}
          </div>

          <button
            onClick={togglePause}
            style={{
              padding: "9px 14px",
              borderRadius: 8,
              border: "1px solid #475569",
              cursor: "pointer",
              fontWeight: 600,
              background: paused ? "#f59e0b" : "#1e293b",
              color: paused ? "#0b1120" : "#f8fafc",
            }}
          >
            {paused ? "▶ Resume" : "⏸ Pause"}
          </button>

          <button
            onClick={exportLogCSV}
            title="Exports current KPIs, up to 200 stored safety events, and the latest 150 track observations in this tab."
            style={{
              padding: "9px 14px",
              borderRadius: 8,
              border: "1px solid #38bdf8",
              cursor: "pointer",
              fontWeight: 600,
              background: "#0f172a",
              color: "#38bdf8",
            }}
          >
            📥 Export Log (CSV)
          </button>

          <button
            onClick={toggleISAC}
            style={{
              padding: "10px 18px",
              borderRadius: 8,
              border: "none",
              cursor: "pointer",
              fontWeight: 700,
              background: data?.isac_enabled ? "#22c55e" : "#ef4444",
              color: "#0b1120",
            }}
          >
            {data?.isac_enabled ? "5G-ISAC: ON (Active Sensing)" : "5G-ISAC: OFF (Local Sensing)"}
          </button>
        </div>
      </header>

      <div role="group" aria-label="Fleet status" style={{ display: "grid", gridTemplateColumns: "repeat(2, minmax(0, 1fr))", gap: 12, marginBottom: 16 }}>
        {[{ id: "AGV-01", label: "AGV 1" }, { id: "AGV-02", label: "AGV 2" }].map(({ id, label }) => {
          const agv = data?.fleet.find((item) => item.id === id);
          const moving = agv?.status === "MOVING" || agv?.status === "REROUTING";
          const color = !agv ? "#94a3b8" : moving ? "#4ade80" : "#f87171";
          const status = !agv ? "Awaiting data" : moving ? "Moving" : "Stopped";
          return (
            <div key={id} role="status" aria-label={`${label}: ${status}`} style={{
              height: 76, boxSizing: "border-box", padding: "12px 16px", borderRadius: 8,
              display: "flex", alignItems: "center", gap: 12,
              background: !agv ? "#1e293b" : moving ? "#052e16" : "#450a0a",
              border: `1px solid ${!agv ? "#334155" : moving ? "#166534" : "#991b1b"}`,
            }}>
              <span aria-hidden="true" style={{ width: 10, height: 10, borderRadius: "50%", background: color, flexShrink: 0 }} />
              <div>
                <div style={{ fontSize: 12, color: "#cbd5e1", marginBottom: 4 }}>{label}</div>
                <div style={{ fontSize: 16, fontWeight: 700, lineHeight: "20px", color, whiteSpace: "nowrap" }}>{status}</div>
              </div>
            </div>
          );
        })}
      </div>

      <div style={{ display: "grid", gridTemplateColumns: "1fr 1.3fr", gap: 20 }}>
        <RangeDopplerMap heatmap={data?.rd_heatmap_db ?? []} isacEnabled={data?.isac_enabled ?? false} />
        <YardDigitalTwin
          fleet={data?.fleet ?? []}
          staticObstacles={data?.static_obstacles ?? []}
          dynamicObstacles={data?.dynamic_obstacles ?? []}
        />
      </div>

      <div style={{ display: "grid", gridTemplateColumns: "1fr 1.35fr", gap: 20, marginTop: 20 }}>
        <div style={{ background: "#1e293b", padding: 16, borderRadius: 12, display: "flex", flexDirection: "column" }}>
          <h3 style={{ marginTop: 0, marginBottom: 8 }}>
            🎯 GNN Kalman Tracks ({m?.confirmed_tracks ?? 0} confirmed / {data?.tracks.length ?? 0} current)
          </h3>
          <div style={{ fontSize: 12, color: "#94a3b8", marginBottom: 8 }}>History: latest 150 observations in this tab. Reloading clears this history.</div>
          <div style={{ maxHeight: 240, overflowY: "auto", paddingRight: 6 }}>
            {trackHistory.length === 0 ? (
              <div style={{ fontSize: 13, color: "#64748b" }}>Awaiting track data...</div>
            ) : (
              trackHistory.map((t, idx) => (
                <div
                  key={`${t.frame_id}-${t.track_id}-${idx}`}
                  style={{
                    fontSize: 12,
                    padding: "5px 0",
                    borderBottom: "1px solid #334155",
                    display: "flex",
                    justifyContent: "space-between",
                    gap: 8,
                  }}
                >
                  <span>
                    <span style={{ color: "#64748b" }}>[F{t.frame_id} {t.timestamp}]</span>{" "}
                    Track #{t.track_id} {t.confirmed ? "✅" : "⏳"} — <b>{t.range_m} m</b> | <b>{t.velocity_mps} m/s</b>
                  </span>
                  <span style={{ color: "#94a3b8", whiteSpace: "nowrap" }}>{t.snr_db} dB</span>
                </div>
              ))
            )}
          </div>
        </div>

        <div style={{ background: "#1e293b", padding: 16, borderRadius: 12 }}>
          <h3 style={{ marginTop: 0, marginBottom: 10 }}>📊 Runtime Metrics: ISAC vs No ISAC</h3>
          <table style={{ width: "100%", borderCollapse: "collapse", fontSize: 13 }}>
            <thead>
              <tr style={{ borderBottom: "1px solid #475569", color: "#94a3b8", textAlign: "left" }}>
                <th style={{ padding: "6px 4px" }}>Metric</th>
                <th style={{ padding: "6px 4px", color: "#22c55e" }}>5G-ISAC-EDGE</th>
                <th style={{ padding: "6px 4px", color: "#f87171" }}>No ISAC (Local Sensor)</th>
              </tr>
            </thead>
            <tbody>
              <tr style={{ borderBottom: "1px solid #334155" }}>
                <td style={{ padding: "6px 4px" }} title="Largest raw detection range since backend startup. May include false detections; this is not a validated sensing range.">Farthest raw detection (session)</td>
                <td style={{ padding: "6px 4px" }}><b>{m?.max_detect_range_m ? `${m.max_detect_range_m} m` : "—"}</b></td>
                <td style={{ padding: "6px 4px" }}>2.0 m (simulated local sensor)</td>
              </tr>
              <tr style={{ borderBottom: "1px solid #334155" }}>
                <td style={{ padding: "6px 4px" }}>Radial TTC at stop (smoothed)</td>
                <td style={{ padding: "6px 4px" }}><b>{m?.avg_warning_ttc_s ? `${m.avg_warning_ttc_s} s` : "—"}</b></td>
                <td style={{ padding: "6px 4px" }}>Not measured</td>
              </tr>
              <tr style={{ borderBottom: "1px solid #334155" }}>
                <td style={{ padding: "6px 4px" }}>Edge processing time (smoothed)</td>
                <td style={{ padding: "6px 4px" }}><b>{m?.avg_reaction_ms ?? 0} ms</b></td>
                <td style={{ padding: "6px 4px" }}>Onboard response (not measured)</td>
              </tr>
              <tr style={{ borderBottom: "1px solid #334155" }}>
                <td style={{ padding: "6px 4px" }}>Radio detections / ignored while OFF</td>
                <td style={{ padding: "6px 4px" }}><b>{m?.isac_on_detections ?? 0}</b> detections</td>
                <td style={{ padding: "6px 4px" }}><b>{m?.isac_off_blind_misses ?? 0}</b> ignored</td>
              </tr>
              <tr style={{ borderBottom: "1px solid #334155" }}>
                <td style={{ padding: "6px 4px" }}>Obstacle frames / early stop warnings</td>
                <td style={{ padding: "6px 4px" }}><b>{m?.reroutes_triggered ?? 0}</b> frames | <b>{m?.collisions_avoided ?? 0}</b> warnings</td>
                <td style={{ padding: "6px 4px" }}>No ISAC-based rerouting</td>
              </tr>
              <tr>
                <td style={{ padding: "6px 4px" }}>Core algorithms</td>
                <td style={{ padding: "6px 4px" }} colSpan={2}>
                  <span style={{ color: "#38bdf8" }}>MMSE + 2D-FFT</span> · <span style={{ color: "#a78bfa" }}>GNN Hungarian</span> · <span style={{ color: "#34d399" }}>Space-Time A*</span>
                </td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
