"""FastAPI Edge Server: Nhận dữ liệu 5G-ISAC từ ZMQ -> Tracking -> Safety -> Orchestrator -> WebSocket UI."""
import asyncio
import json
import math
import os
import sqlite3
import sys
import time
import tempfile
import uuid
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Dict, List, Set

# Hỗ trợ chạy cả `uvicorn edge_server.app:app` (từ root) lẫn `uvicorn app:app` (từ trong edge_server/)
_ROOT_DIR = str(Path(__file__).resolve().parent.parent)
if _ROOT_DIR not in sys.path:
    sys.path.insert(0, _ROOT_DIR)

import zmq
import zmq.asyncio
from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, StreamingResponse
from starlette.background import BackgroundTask

from edge_server.agv_gateway import AGVGateway
from edge_server.control import FleetController
from edge_server.database import (get_recent_events, get_track_history_end, init_db,
                                  log_safety_event, log_track_observations)
from edge_server.fleet_orchestrator import FleetOrchestrator
from edge_server.log_export import stream_logs_csv
from edge_server.figure_export import build_figure_archive
from edge_server.safety_monitor import SafetyMonitor
from edge_server.tracker import MultiTargetTracker
from edge_server.yard_simulation import YardSimulation
from edge_server.yard_history import (init_history, append_records, history_end,
                                      telemetry_rows, add_yard_export)


class EdgeState:
    def __init__(self):
        self.isac_enabled: bool = True
        self.paused: bool = False
        self.agv_step_interval: int = 8  # So frame moi buoc di chuyen AGV (lon hon = cham, de quan sat)
        self.tracker = MultiTargetTracker()
        self.orchestrator = FleetOrchestrator()
        self.safety = SafetyMonitor()
        self.gateway = AGVGateway()
        self.controller = FleetController(self.gateway, self.orchestrator, self.safety)
        self.frame_lock = asyncio.Lock()
        self.session_id = uuid.uuid4().hex
        self.tracker_generation = 0
        self.last_frame_monotonic = time.monotonic()
        self.last_source_stamp = None
        self.track_measurement_stamps = {}
        self.sensor_timeout_s = 1.0
        self.ui_clients: Set[WebSocket] = set()
        self.latest_snapshot: Dict = {}
        self.yard = None  # Enabled only at startup; legacy unit/hardware path stays independent.
        self.rf_snapshot = {}
        self.rf_status = 'WAITING_FOR_RF'
        self.simulation_error = ''
        self.metrics = {
            "isac_on_detections": 0,
            "isac_off_blind_misses": 0,
            "avg_reaction_ms": 0.0,
            "confirmed_tracks": 0,
            "reroutes_triggered": 0,
            "collisions_avoided": 0,
            "avg_warning_ttc_s": 0.0,
            "max_detect_range_m": 0.0,
        }


state = EdgeState()


async def publish_snapshot(snapshot):
    state.latest_snapshot = snapshot
    for ws in tuple(state.ui_clients):
        try:
            await asyncio.wait_for(ws.send_json(snapshot), timeout=.1)
        except Exception:
            state.ui_clients.discard(ws)


async def stop_and_publish(reason):
    if state.yard is not None:
        state.rf_status = reason
        await publish_yard_snapshot()
        return
    alerts = await state.controller.stop_all(reason)
    snapshot = dict(state.latest_snapshot)
    snapshot.setdefault('tracks', [])
    snapshot.setdefault('frame_id', None)
    snapshot.setdefault('mode', 'waiting')
    snapshot.setdefault('rd_heatmap_db', [])
    snapshot.setdefault('static_obstacles', [list(p) for p in state.orchestrator.static_obstacles])
    snapshot.setdefault('dynamic_obstacles', [])
    snapshot['metrics'] = dict(state.metrics)
    snapshot['agv_step_interval'] = state.agv_step_interval
    snapshot.update(isac_enabled=state.isac_enabled, paused=state.paused,
                    fleet=list(state.gateway.fleet.values()), alerts=alerts)
    await publish_snapshot(snapshot)


async def check_sensor_timeout():
    if state.yard is not None:
        if time.monotonic()-state.last_frame_monotonic > state.sensor_timeout_s:
            state.rf_status = 'RF_TIMEOUT'
            state.rf_snapshot = {}
        return
    if state.paused:
        await stop_and_publish('PAUSED')
    elif time.monotonic()-state.last_frame_monotonic > state.sensor_timeout_s:
        await stop_and_publish('SENSOR_TIMEOUT')


async def sensor_watchdog():
    while True:
        await asyncio.sleep(.1)
        await check_sensor_timeout()


async def process_isac_frame(data, step_counter):
    async with state.frame_lock:
        await _process_isac_frame(data, step_counter)


async def _process_isac_frame(data, step_counter):
    if state.paused:
        await stop_and_publish('PAUSED')
        return
    t_proc0 = time.perf_counter()
    try:
        stamp = float(data['timestamp'])
        age = time.time()-stamp
        if not math.isfinite(stamp) or not (-.05 <= age <= state.safety.max_age_s):
            raise ValueError('Stale or invalid sensor timestamp')
        if state.last_source_stamp is not None and stamp <= state.last_source_stamp:
            raise ValueError('Non-increasing sensor timestamp')
        raw_dets = data['detections']
        if not isinstance(raw_dets, list):
            raise ValueError('Invalid detections')
        normalized = []
        for det in raw_dets:
            values = [float(det[k]) for k in ('range_m', 'velocity_mps')]
            if not all(math.isfinite(x) for x in values) or values[0] < 0:
                raise ValueError('Invalid radial detection')
            if not math.isfinite(float(det.get('snr_db', 0.))):
                raise ValueError('Invalid SNR')
            normalized.append(dict(range_m=values[0], velocity_mps=values[1], snr_db=float(det.get('snr_db', 0.))))
        raw_dets = normalized
        # Simulation-only scene input for the local proximity sensor. This is
        # independent of CFAR/tracker output and is never accepted as hardware sonar.
        local_obstacles = None
        if data.get('mode') == 'simulation' and 'simulation_obstacles' in data:
            scene = data['simulation_obstacles']
            if not isinstance(scene, list) or len(scene) > 1024:
                raise ValueError('Invalid simulation scene')
            local_obstacles = set()
            for pos in scene:
                if (not isinstance(pos, list) or len(pos) != 2 or
                    any(type(x) is not int for x in pos) or
                    not (0 <= pos[0] < 20 and 0 <= pos[1] < 12)):
                    raise ValueError('Invalid simulation obstacle')
                local_obstacles.add(tuple(pos))
    except (KeyError, TypeError, ValueError):
        await stop_and_publish('INVALID_SENSOR_FRAME')
        return
    dt = stamp-state.last_source_stamp if state.last_source_stamp is not None else .25
    state.last_source_stamp = stamp
    state.last_frame_monotonic = time.monotonic()
    detections = raw_dets if state.isac_enabled else []
    tracks = state.tracker.step(detections, dt=dt) if state.isac_enabled else []
    for trk in tracks:
        age = max(0., time.time()-stamp)
        track_id = trk['track_id']
        misses = getattr(state.tracker.tracks.get(track_id), 'misses', 0)
        if misses == 0:
            state.track_measurement_stamps[track_id] = stamp
        measured = state.track_measurement_stamps.get(track_id)
        trk.update(age_s=age, measurement_age_s=state.sensor_timeout_s+1 if measured is None else max(0., time.time()-measured))
    active = {t['track_id'] for t in tracks}
    state.track_measurement_stamps = {i: stamp for i, stamp in state.track_measurement_stamps.items() if i in active}
    if tracks:
        try:
            await asyncio.to_thread(log_track_observations, state.session_id, state.tracker_generation,
                                    data.get('frame_id'), stamp, state.isac_enabled, tracks)
        except sqlite3.Error:
            await stop_and_publish('TRACK_STORAGE_FAILED')
            return
    if state.isac_enabled and detections:
        state.metrics['isac_on_detections'] += len(detections)
        state.metrics['max_detect_range_m'] = round(max(state.metrics['max_detect_range_m'],
                                                      max(d['range_m'] for d in detections)), 2)
    elif not state.isac_enabled:
        state.metrics['isac_off_blind_misses'] += len(raw_dets)
    state.metrics['confirmed_tracks'] = sum(1 for t in tracks if t.get('confirmed'))
    if state.yard is not None:
        state.rf_status = 'RF_LIVE'
        state.rf_snapshot = dict(frame_id=data.get('frame_id'), tracks=tracks,
                                 rd_heatmap_db=data.get('rd_heatmap_db', []) if state.isac_enabled else [])
        state.metrics['avg_reaction_ms'] = round((time.perf_counter()-t_proc0)*1000, 2)
        return  # Range-only RF data must never become fictional 2D yard obstacles.
    # Illustrative radial-to-yard projection; not a measured 2D pose.
    dyn_obstacles = {(min(19, max(0, int(t['range_m']*.7))), 5) for t in tracks
                     if t['confirmed'] and abs(t['velocity_mps']) > .2}
    alerts = await state.controller.update(tracks, dyn_obstacles, enabled=state.isac_enabled,
        advance=step_counter % max(1, state.agv_step_interval) == 0,
        step_dt=dt*max(1, state.agv_step_interval), sensor_age_s=max(0., time.time()-stamp),
        local_obstacles=local_obstacles)
    for al in alerts:
        if al['distance_m'] is not None and al['distance_m'] > 2.:
            # Legacy key: early-warning count, not proven avoided collisions.
            state.metrics['collisions_avoided'] += 1
        if al['ttc_s'] is not None:
            old = state.metrics['avg_warning_ttc_s']
            state.metrics['avg_warning_ttc_s'] = round(al['ttc_s'] if old == 0 else .8*old+.2*al['ttc_s'], 2)
        log_safety_event(al['agv_id'], al['action'], state.isac_enabled,
                         al['distance_m'], al['ttc_s'], al['reason'])
    if dyn_obstacles and state.isac_enabled:
        state.metrics['reroutes_triggered'] += 1
    proc_ms = (time.perf_counter()-t_proc0)*1000
    old = state.metrics['avg_reaction_ms']
    state.metrics['avg_reaction_ms'] = round(proc_ms if old == 0 else .85*old+.15*proc_ms, 2)
    await publish_snapshot(dict(frame_id=data.get('frame_id'), mode=data.get('mode'),
        isac_enabled=state.isac_enabled, paused=state.paused, agv_step_interval=state.agv_step_interval,
        rd_heatmap_db=data.get('rd_heatmap_db', []) if state.isac_enabled else [], tracks=tracks,
        fleet=list(state.gateway.fleet.values()), static_obstacles=[list(p) for p in state.orchestrator.static_obstacles],
        dynamic_obstacles=[list(p) for p in dyn_obstacles], alerts=alerts, metrics=dict(state.metrics)))


async def isac_zmq_consumer():
    ctx = zmq.asyncio.Context()
    sub = ctx.socket(zmq.SUB)
    sub.setsockopt(zmq.LINGER, 0)
    sub.connect(os.getenv('ZMQ_SUB_ADDR', 'tcp://127.0.0.1:5555'))
    sub.setsockopt_string(zmq.SUBSCRIBE, 'isac')
    step_counter = 0
    try:
        while True:
            msg = await sub.recv_string()
            try:
                _, payload = msg.split(' ', 1)
                data = json.loads(payload)
            except (ValueError, TypeError):
                await stop_and_publish('INVALID_SENSOR_FRAME')
                continue
            await process_isac_frame(data, step_counter)
            step_counter += 1
    finally:
        sub.close()
        ctx.term()


async def publish_yard_snapshot():
    yard = state.yard.snapshot()
    radio=dict(frame_id=None,tracks=[],rd_heatmap_db=[])
    radio.update(state.rf_snapshot)
    await publish_snapshot(dict(**radio,
        mode='synthetic-yard',isac_enabled=state.isac_enabled,paused=state.paused,
        agv_step_interval=state.agv_step_interval,fleet=yard['fleet'],yard=yard,
        rf_status=state.rf_status,simulation_error=state.simulation_error,
        metrics=dict(state.metrics),static_obstacles=[],dynamic_obstacles=[],alerts=[]))


async def persist_yard():
    snapshot=state.yard.snapshot()
    pending=list(state.yard.pending_events)
    records=[('telemetry',snapshot['sim_time_s'],row) for row in telemetry_rows(snapshot,state.isac_enabled)]
    records.extend(('events',e['sim_time_s'],e) for e in pending)
    last_job=getattr(state,'yard_last_job',0)
    jobs=[j for j in state.yard.jobs if j['job_id']>last_job]
    records.extend(('jobs',j['completed_s'],j) for j in jobs)
    await asyncio.to_thread(append_records,state.session_id,records)
    del state.yard.pending_events[:len(pending)]
    if jobs:state.yard_last_job=jobs[-1]['job_id']


async def yard_loop():
    accumulator=0.
    last_recorded_step=-1
    while True:
        started=time.monotonic()
        async with state.frame_lock:
            if not state.paused:
                accumulator+=8/max(1,state.agv_step_interval)
                while accumulator>=1:
                    state.yard.tick(enabled=state.isac_enabled)
                    accumulator-=1
            if (state.yard.steps//20 != last_recorded_step or
                    (state.yard.crashed and state.yard.pending_events)):
                try:
                    await persist_yard()
                    state.simulation_error=''
                    last_recorded_step=state.yard.steps//20
                except sqlite3.Error:
                    state.paused=True
                    state.simulation_error='SIMULATION_STORAGE_FAILED: paused; check disk/database'
            await publish_yard_snapshot()
        await asyncio.sleep(max(.001,.05-(time.monotonic()-started)))


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    init_history()
    state.yard = None
    if os.getenv('YARD_SIMULATION','1') != '0':
        state.session_id = uuid.uuid4().hex
        state.yard_last_job = 0
        state.yard = YardSimulation(seed=int(os.getenv('YARD_SEED','42')), layout_scale=.75)
        state.agv_step_interval = 1  # Presentation default: 8 simulated seconds per real second.
        append_records(state.session_id,[('config',0.,state.yard.config)])
    tasks = [asyncio.create_task(isac_zmq_consumer()), asyncio.create_task(sensor_watchdog())]
    if state.yard is not None:
        tasks.append(asyncio.create_task(yard_loop()))
    try:
        yield
    finally:
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
        if state.yard is not None:
            await persist_yard()
        await state.controller.stop_all('SERVER_SHUTDOWN')


app = FastAPI(title="5G-ISAC-EDGE Port Orchestrator", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/health")
def health():
    return {"status": "ok", "isac_enabled": state.isac_enabled,
            'yard_simulation': state.yard is not None}


@app.post("/api/isac/toggle")
async def toggle_isac(enabled: bool):
    """Bật/Tắt 5G-ISAC để demo so sánh trực tiếp Có ISAC vs Không có ISAC."""
    async with state.frame_lock:
        if state.isac_enabled != enabled:
            state.tracker = MultiTargetTracker()
            state.tracker_generation += 1
            state.track_measurement_stamps.clear()
            state.metrics['confirmed_tracks'] = 0
        state.isac_enabled = enabled
        if state.yard is not None:
            state.rf_snapshot = {}
        state.latest_snapshot = dict(state.latest_snapshot, tracks=[], dynamic_obstacles=[], rd_heatmap_db=[])
        await stop_and_publish('PAUSED' if state.paused else 'WAITING_FOR_SENSOR' if enabled else 'WAITING_FOR_LOCAL_SENSOR')
    return {"isac_enabled": state.isac_enabled}


@app.post("/api/sim/pause")
async def toggle_pause(paused: bool):
    """Tạm dừng / Tiếp tục luồng cập nhật Digital Twin để quan sát."""
    async with state.frame_lock:
        state.paused = paused
        await stop_and_publish('PAUSED' if paused else 'WAITING_FOR_SENSOR')
    return {"paused": state.paused}


@app.post("/api/sim/speed")
def set_sim_speed(step_interval: int = 8):
    """Điều chỉnh tốc độ di chuyển AGV (số frame mỗi bước, càng lớn càng chậm)."""
    state.agv_step_interval = max(1, min(30, step_interval))
    return {"agv_step_interval": state.agv_step_interval}


@app.post('/api/yard/lane')
async def set_yard_lane(lane_id: str, closed: bool):
    if state.yard is None:
        raise HTTPException(409,'Lane controls require synthetic yard mode')
    async with state.frame_lock:
        edge=lane_id.split('>')
        try:
            if len(edge)!=2:raise ValueError('Invalid lane ID')
            state.yard.set_closure(edge,closed)
        except ValueError as exc:
            raise HTTPException(400,str(exc)) from exc
        await publish_yard_snapshot()
    return dict(lane_id=lane_id,closed=closed,effective='After any occupied corridor drains')


@app.get("/api/events")
def recent_events(limit: int = 200):
    return {"events": get_recent_events(limit=limit)}


@app.get('/api/logs/export.csv')
def export_logs_csv():
    """Download all archived track states up to the start of this request."""
    last_id = get_track_history_end()
    contents = stream_logs_csv(dict(state.metrics), state.latest_snapshot.get('frame_id'),
                              state.isac_enabled, state.session_id, state.tracker_generation,
                              get_recent_events(limit=200), last_id)
    filename = f'5g_isac_edge_log_{time.time_ns()}.csv'
    return StreamingResponse(contents, media_type='text/csv; charset=utf-8', headers={
        'Content-Disposition': f'attachment; filename="{filename}"',
        'Cache-Control': 'no-store',
    })


@app.get('/api/logs/export.zip')
async def download_logs_with_figures():
    # Capture transitions made while paused and the last partial telemetry second.
    if state.yard is not None:
        async with state.frame_lock:
            try:
                await persist_yard()
            except sqlite3.Error as exc:
                state.paused=True
                state.simulation_error='SIMULATION_STORAGE_FAILED: paused; check disk/database'
                raise HTTPException(503,'Simulation history could not be saved; retry after storage recovery') from exc
    return await asyncio.to_thread(export_logs_with_figures)


def export_logs_with_figures():
    """Build figures from one fixed CSV snapshot, then download both as ZIP."""
    directory = tempfile.TemporaryDirectory(prefix='isac-figure-export-')
    try:
        yard_end = history_end()
        last_id = get_track_history_end()
        contents = stream_logs_csv(dict(state.metrics), state.latest_snapshot.get('frame_id'),
                                  state.isac_enabled, state.session_id, state.tracker_generation,
                                  get_recent_events(limit=200), last_id)
        archive = build_figure_archive(contents, Path(directory.name))
        if yard_end > 0:
            add_yard_export(archive, Path(directory.name), yard_end)
        return FileResponse(archive,media_type='application/zip',
                            filename=f'5g_isac_edge_export_{time.time_ns()}.zip',
                            headers={'Cache-Control':'no-store'},
                            background=BackgroundTask(directory.cleanup))
    except Exception:
        directory.cleanup()
        raise


@app.websocket("/ws/telemetry")
async def ws_telemetry(ws: WebSocket):
    await ws.accept()
    state.ui_clients.add(ws)
    if state.latest_snapshot:
        await ws.send_json(state.latest_snapshot)
    try:
        while True:
            await ws.receive_text()
    except WebSocketDisconnect:
        state.ui_clients.discard(ws)


@app.websocket("/ws/agv/{agv_id}")
async def ws_agv(ws: WebSocket, agv_id: str):
    if state.yard is not None:
        await ws.close(code=1008,reason='Synthetic yard mode. Set YARD_SIMULATION=0 for hardware control.')
        return
    if not await state.gateway.register_esp32(agv_id, ws):
        return
    try:
        while True:
            telemetry = await ws.receive_json()
            if not state.gateway.update_telemetry(agv_id, telemetry, ws):
                await stop_and_publish('INVALID_AGV_TELEMETRY')
    except (WebSocketDisconnect, ValueError):
        pass
    finally:
        state.gateway.unregister_esp32(agv_id, ws)
