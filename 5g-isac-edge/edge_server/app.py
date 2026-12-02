"""FastAPI Edge Server: Nhận dữ liệu 5G-ISAC từ ZMQ -> Tracking -> Safety -> Orchestrator -> WebSocket UI."""
import asyncio
import json
import os
import sys
import time
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Dict, List, Set

# Hỗ trợ chạy cả `uvicorn edge_server.app:app` (từ root) lẫn `uvicorn app:app` (từ trong edge_server/)
_ROOT_DIR = str(Path(__file__).resolve().parent.parent)
if _ROOT_DIR not in sys.path:
    sys.path.insert(0, _ROOT_DIR)

import zmq
import zmq.asyncio
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware

from edge_server.agv_gateway import AGVGateway
from edge_server.database import get_recent_events, init_db, log_safety_event
from edge_server.fleet_orchestrator import FleetOrchestrator
from edge_server.safety_monitor import SafetyMonitor
from edge_server.tracker import MultiTargetTracker


class EdgeState:
    def __init__(self):
        self.isac_enabled: bool = True
        self.paused: bool = False
        self.agv_step_interval: int = 8  # So frame moi buoc di chuyen AGV (lon hon = cham, de quan sat)
        self.tracker = MultiTargetTracker()
        self.orchestrator = FleetOrchestrator()
        self.safety = SafetyMonitor()
        self.gateway = AGVGateway()
        self.ui_clients: Set[WebSocket] = set()
        self.latest_snapshot: Dict = {}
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


async def isac_zmq_consumer() -> None:
    """Lắng nghe luồng Range-Doppler & Detections từ isac_node qua ZeroMQ."""
    zmq_addr = os.getenv("ZMQ_SUB_ADDR", "tcp://127.0.0.1:5555")
    ctx = zmq.asyncio.Context()
    sub = ctx.socket(zmq.SUB)
    sub.connect(zmq_addr)
    sub.setsockopt_string(zmq.SUBSCRIBE, "isac")

    step_counter = 0
    try:
        while True:
            msg = await sub.recv_string()
            if state.paused:
                continue
            t_proc0 = time.perf_counter()
            _, raw_json = msg.split(" ", 1)
            data = json.loads(raw_json)

            raw_dets = data.get("detections", [])
            detections = raw_dets if state.isac_enabled else []
            tracks = state.tracker.step(detections, dt=0.1)

            if state.isac_enabled and detections:
                state.metrics["isac_on_detections"] += len(detections)
                max_r = max(d["range_m"] for d in detections)
                state.metrics["max_detect_range_m"] = round(
                    max(state.metrics["max_detect_range_m"], max_r), 2
                )
            elif not state.isac_enabled:
                state.metrics["isac_off_blind_misses"] += len(raw_dets)

            state.metrics["confirmed_tracks"] = sum(1 for t in tracks if t.get("confirmed"))

            # Quy đổi 1 vài track vật cản sang ô lưới để minh họa Re-routing
            dyn_obstacles = set()
            for trk in tracks:
                if trk["confirmed"] and abs(trk["velocity_mps"]) > 0.2:
                    gx = min(19, max(0, int(trk["range_m"] * 0.7)))
                    dyn_obstacles.add((gx, 5))

            alerts = state.safety.evaluate(state.gateway.fleet, tracks, state.isac_enabled)
            for al in alerts:
                if al["distance_m"] > 2.0:
                    state.metrics["collisions_avoided"] += 1
                if state.metrics["avg_warning_ttc_s"] == 0.0:
                    state.metrics["avg_warning_ttc_s"] = al["ttc_s"]
                else:
                    state.metrics["avg_warning_ttc_s"] = round(
                        0.8 * state.metrics["avg_warning_ttc_s"] + 0.2 * al["ttc_s"], 2
                    )
                log_safety_event(
                    al["agv_id"],
                    al["action"],
                    state.isac_enabled,
                    al["distance_m"],
                    al["ttc_s"],
                    f"Track #{al['track_id']}",
                )

            # Lập lại lộ trình Space-Time A* cho toàn đội xe AGV
            fleet_tasks = {
                agv_id: ((agv["pos"][0], agv["pos"][1]), (agv["goal"][0], agv["goal"][1]))
                for agv_id, agv in state.gateway.fleet.items()
            }
            planned_paths = state.orchestrator.plan_fleet(fleet_tasks, dyn_obstacles)
            if dyn_obstacles and state.isac_enabled:
                state.metrics["reroutes_triggered"] += 1
            for agv_id, agv in state.gateway.fleet.items():
                agv["path"] = planned_paths.get(agv_id, [(agv["pos"][0], agv["pos"][1])])
                agv["status"] = (
                    "REROUTING"
                    if dyn_obstacles and state.isac_enabled
                    else "MOVING"
                )
                await state.gateway.send_command(
                    agv_id,
                    {"cmd": "PATH_UPDATE", "path": agv["path"], "status": agv["status"]},
                )

            if step_counter % max(1, state.agv_step_interval) == 0:
                state.gateway.step_simulated_agvs()
            step_counter += 1

            proc_ms = (time.perf_counter() - t_proc0) * 1000.0
            state.metrics["avg_reaction_ms"] = round(
                proc_ms if state.metrics["avg_reaction_ms"] == 0.0 else (0.85 * state.metrics["avg_reaction_ms"] + 0.15 * proc_ms),
                2,
            )

            snapshot = {
                "frame_id": data.get("frame_id"),
                "mode": data.get("mode"),
                "isac_enabled": state.isac_enabled,
                "paused": state.paused,
                "agv_step_interval": state.agv_step_interval,
                "rd_heatmap_db": data.get("rd_heatmap_db", []) if state.isac_enabled else [],
                "tracks": tracks,
                "fleet": list(state.gateway.fleet.values()),
                "static_obstacles": [list(p) for p in state.orchestrator.static_obstacles],
                "dynamic_obstacles": [list(p) for p in dyn_obstacles],
                "alerts": alerts,
                "metrics": state.metrics,
            }
            state.latest_snapshot = snapshot

            # Broadcast tới toàn bộ Web Dashboard đang kết nối
            dead_clients: List[WebSocket] = []
            for ws in state.ui_clients:
                try:
                    await ws.send_json(snapshot)
                except Exception:
                    dead_clients.append(ws)
            for ws in dead_clients:
                state.ui_clients.discard(ws)
    finally:
        sub.close()
        ctx.term()


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    task = asyncio.create_task(isac_zmq_consumer())
    yield
    task.cancel()


app = FastAPI(title="5G-ISAC-EDGE Port Orchestrator", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/health")
def health():
    return {"status": "ok", "isac_enabled": state.isac_enabled}


@app.post("/api/isac/toggle")
def toggle_isac(enabled: bool):
    """Bật/Tắt 5G-ISAC để demo so sánh trực tiếp Có ISAC vs Không có ISAC."""
    state.isac_enabled = enabled
    return {"isac_enabled": state.isac_enabled}


@app.post("/api/sim/pause")
def toggle_pause(paused: bool):
    """Tạm dừng / Tiếp tục luồng cập nhật Digital Twin để quan sát."""
    state.paused = paused
    return {"paused": state.paused}


@app.post("/api/sim/speed")
def set_sim_speed(step_interval: int = 8):
    """Điều chỉnh tốc độ di chuyển AGV (số frame mỗi bước, càng lớn càng chậm)."""
    state.agv_step_interval = max(1, min(30, step_interval))
    return {"agv_step_interval": state.agv_step_interval}


@app.get("/api/events")
def recent_events(limit: int = 200):
    return {"events": get_recent_events(limit=limit)}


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
    await state.gateway.register_esp32(agv_id, ws)
    try:
        while True:
            telemetry = await ws.receive_json()
            if agv_id in state.gateway.fleet:
                state.gateway.fleet[agv_id].update(telemetry)
    except WebSocketDisconnect:
        state.gateway.unregister_esp32(agv_id)
