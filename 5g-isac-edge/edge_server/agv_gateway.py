"""Quản lý đội xe AGV (kết nối ESP32 thật qua WebSocket + AGV ảo chạy demo)."""
from typing import Dict, List, Tuple
from fastapi import WebSocket


class AGVGateway:
    def __init__(self):
        self.connections: Dict[str, WebSocket] = {}
        self.fleet: Dict[str, Dict] = {
            "AGV-01": {
                "id": "AGV-01",
                "pos": [1, 5],
                "goal": [18, 5],
                "path": [],
                "status": "MOVING",
                "speed_mps": 1.2,
                "estimated_range_m": 12.0,
                "mode": "SIMULATED",
            },
            "AGV-02": {
                "id": "AGV-02",
                "pos": [18, 1],
                "goal": [1, 10],
                "path": [],
                "status": "MOVING",
                "speed_mps": 1.0,
                "estimated_range_m": 18.0,
                "mode": "SIMULATED",
            },
        }

    async def register_esp32(self, agv_id: str, ws: WebSocket) -> None:
        await ws.accept()
        self.connections[agv_id] = ws
        if agv_id in self.fleet:
            self.fleet[agv_id]["mode"] = "HARDWARE_ESP32"

    def unregister_esp32(self, agv_id: str) -> None:
        self.connections.pop(agv_id, None)
        if agv_id in self.fleet:
            self.fleet[agv_id]["mode"] = "SIMULATED"

    async def send_command(self, agv_id: str, command: Dict) -> None:
        ws = self.connections.get(agv_id)
        if ws is not None:
            try:
                await ws.send_json(command)
            except Exception:
                self.unregister_esp32(agv_id)

    def step_simulated_agvs(self) -> None:
        """Di chuyển AGV ảo dọc theo lộ trình A* đã tính."""
        for agv in self.fleet.values():
            if agv["status"] == "EMERGENCY_STOP":
                continue
            path: List[Tuple[int, int]] = agv.get("path", [])
            if len(path) > 1:
                next_cell = path[1]
                agv["pos"] = [next_cell[0], next_cell[1]]
                if agv["pos"] == agv["goal"]:
                    # Đảo chiều để demo tuần hoàn
                    agv["goal"], agv["pos"] = agv["pos"], agv["pos"]
                    agv["goal"] = [1, 5] if agv["goal"] == [18, 5] else [18, 5]
