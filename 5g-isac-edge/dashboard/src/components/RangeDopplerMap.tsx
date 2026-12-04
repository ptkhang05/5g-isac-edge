import React, { useEffect, useRef } from "react";

interface Props {
  heatmap: number[][];
  isacEnabled: boolean;
}

export const RangeDopplerMap: React.FC<Props> = ({ heatmap, isacEnabled }) => {
  const canvasRef = useRef<HTMLCanvasElement | null>(null);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext("2d");
    if (!ctx) return;

    ctx.fillStyle = "#0f172a";
    ctx.fillRect(0, 0, canvas.width, canvas.height);

    if (!isacEnabled || !heatmap.length) {
      ctx.fillStyle = "#94a3b8";
      ctx.font = "14px sans-serif";
      ctx.fillText("No current RF data", 40, canvas.height / 2);
      return;
    }

    const rows = heatmap.length;
    const cols = heatmap[0].length;
    const cellW = canvas.width / cols;
    const cellH = canvas.height / rows;

    for (let r = 0; r < rows; r++) {
      for (let c = 0; c < cols; c++) {
        const val = heatmap[r][c];
        const norm = Math.max(0, Math.min(1, (val + 40) / 45));
        const hue = Math.round((1 - norm) * 240);
        ctx.fillStyle = `hsl(${hue}, 90%, ${20 + norm * 45}%)`;
        ctx.fillRect(c * cellW, (rows - 1 - r) * cellH, Math.ceil(cellW), Math.ceil(cellH));
      }
    }
  }, [heatmap, isacEnabled]);

  return (
    <div style={{ background: "#1e293b", padding: 16, borderRadius: 12 }}>
      <h3 style={{ marginTop: 0 }}>📡 OFDM Range–Doppler · 3.5 GHz</h3>
      <canvas ref={canvasRef} width={380} height={260} style={{ width: "100%", maxWidth: 380, height: 180, objectFit: "contain", display: "block", borderRadius: 8 }} />
      <div style={{ display: "flex", justifyContent: "space-between", fontSize: 12, color: "#94a3b8", marginTop: 6 }}>
        <span>-v (Approach)</span>
        <span>Velocity (m/s)</span>
        <span>+v (Recede)</span>
      </div>
    </div>
  );
};
