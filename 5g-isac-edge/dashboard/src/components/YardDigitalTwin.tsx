import React from "react";

interface AGV {
  id: string;
  pos: [number, number];
  goal: [number, number];
  path: [number, number][];
  status: string;
}

interface Props {
  fleet: AGV[];
  staticObstacles: [number, number][];
  dynamicObstacles: [number, number][];
}

export const YardDigitalTwin: React.FC<Props> = ({
  fleet,
  staticObstacles,
  dynamicObstacles,
}) => {
  const W = 20;
  const H = 12;
  const cell = 26;

  const isStatic = (x: number, y: number) => staticObstacles.some(([ox, oy]) => ox === x && oy === y);
  const isDynamic = (x: number, y: number) => dynamicObstacles.some(([ox, oy]) => ox === x && oy === y);

  return (
    <div style={{ background: "#1e293b", padding: 16, borderRadius: 12 }}>
      <h3 style={{ marginTop: 0 }}>🏗️ Container Yard Digital Twin (2D)</h3>
      <svg width={W * cell} height={H * cell} style={{ background: "#0f172a", borderRadius: 8, width: "100%", height: "auto" }} viewBox={`0 0 ${W * cell} ${H * cell}`}>
        {Array.from({ length: H }).map((_, y) =>
          Array.from({ length: W }).map((__, x) => {
            let fill = "#111827";
            if (isStatic(x, y)) fill = "#334155";
            if (isDynamic(x, y)) fill = "#ef4444";
            return (
              <rect
                key={`${x}-${y}`}
                x={x * cell}
                y={y * cell}
                width={cell - 1}
                height={cell - 1}
                fill={fill}
                rx={3}
              />
            );
          })
        )}

        {fleet.map((agv) => (
          <g key={agv.id}>
            <title>{agv.id} — {agv.status === "EMERGENCY_STOP" ? "Đang dừng" : agv.status}</title>
            {agv.path.length > 1 && (
              <polyline
                fill="none"
                stroke="#38bdf8"
                strokeWidth={2}
                strokeDasharray="4 2"
                points={agv.path.map(([px, py]) => `${px * cell + cell / 2},${py * cell + cell / 2}`).join(" ")}
              />
            )}
            <circle
              cx={agv.pos[0] * cell + cell / 2}
              cy={agv.pos[1] * cell + cell / 2}
              r={cell * 0.35}
              fill={agv.status === "EMERGENCY_STOP" ? "#ef4444" : agv.status === "REROUTING" ? "#f59e0b" : "#22c55e"}
            />
            <text
              x={agv.pos[0] * cell + 2}
              y={agv.pos[1] * cell + cell - 4}
              fontSize={8}
              fill="#fff"
            >
              {agv.id}
            </text>
          </g>
        ))}
      </svg>
      <div style={{ fontSize: 12, color: "#94a3b8", marginTop: 8 }}>
        🟩 AGV Moving &nbsp;|&nbsp; 🟨 AGV Rerouting &nbsp;|&nbsp; 🛑 AGV Stop &nbsp;|&nbsp; 🟥 ISAC Detected Obstacle &nbsp;|&nbsp; ⬛ Container Block
      </div>
    </div>
  );
};
