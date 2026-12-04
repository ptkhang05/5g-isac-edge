import React, { useState } from 'react';

type Point = [number, number];
interface Road { id: string; start: Point; end: Point; width: number }
interface Obstacle { id: string; x: number; y: number; width: number; height: number }
export interface YardVehicle {
  id: string; pos: Point; heading_rad: number; speed_mps: number; length_m: number; width_m: number;
  battery_pct: number; loaded: boolean; phase: string; reason: string; completed: number;
  distance_m: number; energy_pct: number; wait_s: number; path: Point[]; goal: string;
}
export interface YardState {
  sim_time_s: number; seed: number; fleet: YardVehicle[]; completed_jobs: number; collision: boolean; halted: boolean; halt_reason: string; crossing_active: boolean;
  map: { width: number; height: number; roads: Road[]; blocks: { x: number; y: number; width: number; height: number }[];
    junctions: { id: string; pos: Point }[]; stations: { id: string; name: string; kind: string; pos: Point }[] };
  obstacles: Obstacle[]; observations: Record<string, Obstacle[]>; closed_lanes: string[];
  events: { sequence: number; sim_time_s: number; kind: string; agv_id: string; detail: string }[];
  jobs: { job_id: number; agv_id: string; cycle_time_s: number }[];
}
const colors = ['#38bdf8', '#c4b5fd'];
const panel: React.CSSProperties = { background: '#162235', border: '1px solid #334155', borderRadius: 12, padding: 16 };

export function TerminalYard({ yard, enabled, paused, api }: { yard: YardState; enabled: boolean; paused: boolean; api: string }) {
  const [lane, setLane] = useState('');
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const selected = lane || yard.map.roads[0]?.id;
  const closed = yard.closed_lanes.includes(selected);
  const scale = yard.map.width / 160;
  const nodeLabel = (id: string) => yard.map.stations.find(s => s.id === id)?.name || `Junction (${id.slice(1).split('_').map(v => Number(v)*scale).join(', ')})`;
  const laneLabel = (road: Road) => {
    const [from, to] = road.id.split('>');
    const direction = road.end[0] > road.start[0] ? 'Eastbound' : road.end[0] < road.start[0] ? 'Westbound' : road.end[1] > road.start[1] ? 'Southbound' : 'Northbound';
    return `${direction}: ${nodeLabel(from)} → ${nodeLabel(to)}`;
  };
  const changeLane = async () => {
    setBusy(true); setError('');
    try {
      const response = await fetch(`${api}/api/yard/lane?lane_id=${encodeURIComponent(selected)}&closed=${!closed}`, { method: 'POST' });
      if (!response.ok) throw new Error(await response.text());
    } catch (e) { setError(e instanceof Error ? e.message : 'Lane update failed'); }
    finally { setBusy(false); }
  };
  const totalDistance = yard.fleet.reduce((sum, car) => sum + car.distance_m, 0);
  return <section style={{ ...panel, marginBottom: 20 }} aria-label="Synthetic terminal operations">
    <div style={{ display: 'flex', justifyContent: 'space-between', gap: 12, flexWrap: 'wrap' }}>
      <div><h2 style={{ margin: '0 0 6px', fontSize: 19 }}>Container terminal · {yard.map.width} × {yard.map.height} m</h2>
        <div style={{ color: '#94a3b8', fontSize: 12 }}>Synthetic 2D world · seed {yard.seed} · t = {yard.sim_time_s.toFixed(1)} s · 50 ms physics step</div></div>
      <div style={{ color: yard.halted ? '#f87171' : '#94a3b8', fontSize: 12 }}>
        {yard.halted ? `Simulation halted: ${yard.halt_reason}. All vehicles and pedestrians are frozen. Restart backend to reset.` : 'One-way lanes · 8 m minimum turn radius · reserved routes'}
      </div>
    </div>
    <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(130px, 1fr))', gap: 12, margin: '14px 0' }}>
      {[['Completed jobs', `${yard.completed_jobs}`], ['Fleet distance', `${totalDistance.toFixed(0)} m`],
        ['Active sensing', enabled ? 'Wide · 35 m' : 'Local · 2 m'], ['Traffic policy', 'Shared-road reservations']].map(([label, value]) =>
        <div key={label} style={{ background: '#0f172a', padding: 12, borderRadius: 8 }}><div style={{ fontSize: 11, color: '#94a3b8' }}>{label}</div><b style={{ fontSize: 16 }}>{value}</b></div>)}
    </div>
    <svg viewBox={`0 0 ${yard.map.width} ${yard.map.height + 6}`} role="img" aria-label="Metric yard map with directed lanes, container blocks, stations and vehicle footprints"
      style={{ width: '100%', maxHeight: 660, display: 'block', background: '#0b1322', borderRadius: 8 }}>
      <defs>
        <pattern id="yard-grid" width="10" height="10" patternUnits="userSpaceOnUse"><path d="M 10 0 L 0 0 0 10" fill="none" stroke="#1c293c" strokeWidth=".2" /></pattern>
        <marker id="lane-arrow" viewBox="0 0 5 5" refX="2.5" refY="2.5" markerWidth="3" markerHeight="3" orient="auto"><path d="M0 0 L5 2.5 L0 5" fill="none" stroke="#63758d" strokeWidth="1" /></marker>
      </defs>
      <rect width={yard.map.width} height={yard.map.height} fill="url(#yard-grid)" />
      {yard.map.junctions.map(j => <rect key={j.id} x={j.pos[0] - 11} y={j.pos[1] - 11} width="22" height="22" fill="#1c2a3e" />)}
      {yard.map.roads.map(r => <line key={r.id} x1={r.start[0]} y1={r.start[1]} x2={r.end[0]} y2={r.end[1]} stroke="#243348" strokeWidth={r.width} />)}
      {yard.map.roads.map(r => {
        const x = (r.start[0] + r.end[0]) / 2, y = (r.start[1] + r.end[1]) / 2;
        const d = Math.hypot(r.end[0] - r.start[0], r.end[1] - r.start[1]);
        return <line key={r.id} x1={x} y1={y} x2={x + (r.end[0] - r.start[0]) / d} y2={y + (r.end[1] - r.start[1]) / d} stroke="#63758d" strokeWidth=".35" markerEnd="url(#lane-arrow)" />;
      })}
      <rect x="1" y="1" width={yard.map.width-2} height="3" fill="#0c4a6e" /><text x={yard.map.width/2} y="3.4" fill="#7dd3fc" textAnchor="middle" fontSize="1.8">QUAYSIDE / VESSEL TRANSFER</text>
      <rect x={55*scale} y={64*scale-1.5} width={10*scale} height="3" fill={yard.crossing_active ? '#f59e0b' : '#64748b'} opacity=".65" />
      <text x={49*scale} y={65*scale} textAnchor="end" fontSize="1.8" fill="#fbbf24">{yard.crossing_active ? 'PEDESTRIAN GREEN' : 'VEHICLE GREEN'}</text>
      {yard.map.blocks.map((b, i) => <g key={i}><rect {...b} fill="#273548" stroke="#64748b" strokeWidth=".25" />
        {Array.from({ length: 4 }, (_, k) => <rect key={k} x={b.x + .8} y={b.y + .8 + k * (b.height - 1) / 4} width={b.width - 1.6} height={(b.height - 3) / 4} rx=".3" fill={['#475569', '#3b526c', '#415d65'][i]} stroke="#6c8197" strokeWidth=".15" />)}
        <text x={b.x + b.width / 2} y={b.y + b.height / 2 + .7} textAnchor="middle" fontSize="2" fill="#e2e8f0">STACK {i + 1}</text></g>)}
      {yard.closed_lanes.map(id => { const road = yard.map.roads.find(r => r.id === id); return road && <line key={id} x1={road.start[0]} y1={road.start[1]} x2={road.end[0]} y2={road.end[1]} stroke="#ef4444" strokeWidth="1" strokeDasharray="2 1" />; })}
      {yard.map.stations.map(s => <g key={s.id}><rect x={s.pos[0] - 4} y={s.pos[1] - 2} width="8" height="4" fill={s.kind === 'charger' ? '#064e3b' : '#253d57'} stroke={s.kind === 'charger' ? '#34d399' : '#7dd3fc'} strokeWidth=".3" />
        <text x={s.pos[0]} y={s.pos[1] + 5} textAnchor="middle" fontSize="2" fill="#cbd5e1">{s.id} · {s.kind === 'charger' ? 'CHARGE' : s.kind.toUpperCase()}</text></g>)}
      {yard.fleet.map((car, i) => <g key={car.id}>
        {enabled ? <circle cx={car.pos[0]} cy={car.pos[1]} r="35" fill="none" stroke={colors[i]} strokeWidth=".2" strokeDasharray="1 2" opacity=".3" /> :
          <rect transform={`translate(${car.pos[0]} ${car.pos[1]}) rotate(${car.heading_rad * 180 / Math.PI})`} x={-car.length_m / 2 - 2} y={-car.width_m / 2 - 2} width={car.length_m + 4} height={car.width_m + 4} rx="2" fill="none" stroke={colors[i]} strokeWidth=".2" strokeDasharray="1 2" opacity=".5" />}
        {car.path.length > 1 && <polyline points={car.path.map(p => p.join(',')).join(' ')} fill="none" stroke={colors[i]} strokeWidth=".55" strokeDasharray="1.4 1.4" />}
        <g transform={`translate(${car.pos[0]} ${car.pos[1]}) rotate(${car.heading_rad * 180 / Math.PI})`}>
          <rect x={-car.length_m / 2} y={-car.width_m / 2} width={car.length_m} height={car.width_m} rx=".4" fill={!paused && !yard.halted && car.speed_mps > .01 ? '#22c55e' : '#ef4444'} stroke={colors[i]} strokeWidth=".4" />
          {car.loaded && <rect x="-2.5" y="-.8" width="4.5" height="1.6" fill={colors[i]} />}
          <path d="M2 -.8 L3.2 0 L2 .8" fill="none" stroke="white" strokeWidth=".4" />
        </g>
        <text x={car.pos[0]} y={car.pos[1] - 4} textAnchor="middle" fontSize="2.2" fontWeight="bold" fill={colors[i]}>{car.id}</text>
      </g>)}
      {yard.obstacles.map(o => <g key={o.id}><rect x={o.x - o.width / 2} y={o.y - o.height / 2} width={o.width} height={o.height} fill="none" stroke="#fbbf24" strokeWidth=".45" /><text x={o.x + 2} y={o.y} fill="#fbbf24" fontSize="1.8">{o.id}</text></g>)}
      {Object.entries(yard.observations).flatMap(([id, observations]) => observations.map(o => <circle key={id + o.id} cx={o.x} cy={o.y} r="1.3" fill="#fb923c" opacity=".7" />))}
      <path d={`M5 ${yard.map.height+2} H25 M5 ${yard.map.height+1} V${yard.map.height+3} M25 ${yard.map.height+1} V${yard.map.height+3}`} stroke="#94a3b8" strokeWidth=".3" /><text x="15" y={yard.map.height+5} fill="#94a3b8" textAnchor="middle" fontSize="2">20 m</text>
      <text x={yard.map.width-5} y={yard.map.height+4} textAnchor="end" fontSize="2" fill="#94a3b8">Top view · metres · vehicle footprint 7 × 2.5 m</text>
    </svg>
    <p style={{ fontSize: 12, color: '#94a3b8', margin: '8px 0 16px' }}>Dashed lines: planned routes / sensor envelope. Amber: obstacle truth for evaluation; orange: delayed noisy observations. Containers occlude sensing. RF range–Doppler data below is independent.</p>
    <div style={{ overflowX: 'auto' }}><table style={{ width: '100%', minWidth: 820, fontSize: 12, borderCollapse: 'collapse', textAlign: 'left' }}>
      <thead style={{ color: '#94a3b8' }}><tr>{['Vehicle', 'Job phase / destination', 'Speed', 'Battery', 'Distance', 'Wait', 'Reason'].map(t => <th key={t} style={{ padding: 8 }}>{t}</th>)}</tr></thead>
      <tbody>{yard.fleet.map((car, i) => <tr key={car.id} style={{ borderTop: '1px solid #334155', height: 56 }}>
        <td style={{ color: colors[i], padding: 8 }}>{car.id}<br />{car.loaded ? 'Loaded' : 'Empty'}</td><td>{car.phase.replace(/_/g, ' ')}<br /><span style={{ color: '#94a3b8' }}>{car.goal || '—'} · {car.completed} jobs done</span></td>
        <td>{paused ? 'Paused' : `${car.speed_mps.toFixed(2)} m/s`}</td><td style={{ color: car.battery_pct < 30 ? '#fbbf24' : '#34d399' }}>{car.battery_pct.toFixed(1)}%</td><td>{car.distance_m.toFixed(0)} m</td><td>{car.wait_s.toFixed(0)} s</td><td>{paused ? 'Physics frozen' : car.reason}</td>
      </tr>)}</tbody></table></div>
    <div style={{ display: 'flex', alignItems: 'center', gap: 8, flexWrap: 'wrap', marginTop: 14 }}>
      <label htmlFor="yard-lane" style={{ fontSize: 12 }}>Choose a road section</label>
      <select id="yard-lane" value={selected} onChange={e => setLane(e.target.value)} style={{ background: '#0f172a', color: '#cbd5e1', padding: 7, borderRadius: 5 }}>
        {yard.map.roads.map(r => <option key={r.id} value={r.id}>{laneLabel(r)}</option>)}
      </select>
      <button disabled={busy} onClick={changeLane} style={{ padding: 8, cursor: 'pointer' }}>{closed ? 'Reopen lane' : 'Close lane'}</button>
      <span style={{ fontSize: 11, color: '#94a3b8' }}>An occupied route drains first. New routes avoid closed lanes.</span>
    </div>
    <div style={{ minHeight: 18, fontSize: 12, color: '#f87171' }} role="alert">{error}</div>
    <details><summary style={{ cursor: 'pointer', fontSize: 12 }}>Recent operating events · full saved history in ZIP</summary>
      <div style={{ height: 120, overflowY: 'auto', fontSize: 11, color: '#94a3b8', marginTop: 8 }}>{[...yard.events].reverse().map(e => <div key={e.sequence}>{e.sim_time_s.toFixed(1)} s · {e.agv_id} · {e.kind} {e.detail}</div>)}</div>
    </details>
    <p style={{ fontSize: 11, color: '#94a3b8', marginBottom: 0 }}>Prototype assumptions: 3 m/s empty, 2 m/s loaded, 0.5 m/s² acceleration, 15 s crane service. Disjoint routes run concurrently; overlapping route corridors wait for clearance. Battery and sensing parameters are synthetic; this is not a calibrated terminal digital twin.</p>
  </section>;
}
