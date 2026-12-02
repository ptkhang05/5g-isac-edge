"""Quản lý đội xe AGV (kết nối ESP32 thật qua WebSocket + AGV ảo chạy demo)."""
from typing import Dict, List, Tuple
import asyncio
import math
import time
from fastapi import WebSocket


class AGVGateway:
    def __init__(self):
        self.connections: Dict[str, WebSocket] = {}
        self.motion_updates = {}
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
        for agv in self.fleet.values():
            agv['return_goal'] = list(agv['pos'])
            agv['estimated_range_m'] = self._simulation_range(agv['pos'])
            agv['radial_velocity_mps'] = 0.

    async def register_esp32(self, agv_id: str, ws: WebSocket) -> bool:
        if agv_id not in self.fleet:
            await ws.close(code=1008)
            return False
        await ws.accept()
        self.connections[agv_id] = ws
        self.motion_updates.pop(agv_id, None)
        self.fleet[agv_id].update(mode='HARDWARE_ESP32', status='EMERGENCY_STOP', path=[], stop_reason='WAITING_FOR_LOCALIZATION')
        await self.send_command(agv_id, dict(cmd='EMERGENCY_STOP', status='EMERGENCY_STOP', path=[], reason='WAITING_FOR_LOCALIZATION'))
        return True

    def unregister_esp32(self, agv_id: str, ws=None) -> None:
        if ws is not None and self.connections.get(agv_id) is not ws:
            return
        self.connections.pop(agv_id, None)
        self.motion_updates.pop(agv_id, None)
        if agv_id in self.fleet:
            self.fleet[agv_id].update(mode='DISCONNECTED', status='EMERGENCY_STOP', path=[], stop_reason='AGV_DISCONNECTED')

    def update_telemetry(self, agv_id: str, data: Dict, ws=None) -> bool:
        """Accept timestamped localization only, not device-written goals/status.

        Positive radial velocity is away from the station; position is a grid
        cell. Timestamp is Unix seconds from a synchronized localization source.
        """
        if agv_id not in self.fleet or agv_id not in self.connections:
            return False
        if ws is not None and self.connections[agv_id] is not ws:
            return False
        try:
            pos = data['pos']
            r, v, stamp = (float(data[k]) for k in ('estimated_range_m', 'radial_velocity_mps', 'timestamp'))
            age = time.time()-stamp
            if (len(pos) != 2 or any(type(x) is not int for x in pos) or
                not (0 <= pos[0] < 20 and 0 <= pos[1] < 12) or
                not all(math.isfinite(x) for x in (r, v, stamp)) or r < 0 or not (-.05 <= age <= .3)):
                return False
            self_id = data.get('self_track_id')
            if self_id is not None and (type(self_id) is not int or self_id < 0):
                return False
        except (KeyError, TypeError, ValueError):
            return False
        self.fleet[agv_id].update(pos=list(pos), estimated_range_m=r, radial_velocity_mps=v, self_track_id=self_id)
        self.motion_updates[agv_id] = (time.monotonic(), max(0., age))
        return True

    def motion_age(self, agv_id: str) -> float:
        received, age = self.motion_updates.get(agv_id, (-math.inf, 0.))
        return age+time.monotonic()-received

    @staticmethod
    def _simulation_range(pos) -> float:
        # Illustrative grid projection only, sharing the demo's .7 cells/m scale.
        return math.hypot(pos[0], pos[1]-5)/.7

    def prepare_simulated_motion(self, paths, step_dt):
        if not math.isfinite(step_dt) or step_dt <= 0:
            raise ValueError('Simulation step period must be finite positive')
        for agv_id, agv in self.fleet.items():
            if agv['mode'] != 'SIMULATED':
                continue
            path = paths.get(agv_id, [])
            agv['radial_velocity_mps'] = ((self._simulation_range(path[1])-self._simulation_range(agv['pos']))/step_dt
                                          if len(path) > 1 else 0.)

    async def send_command(self, agv_id: str, command: Dict) -> bool:
        ws = self.connections.get(agv_id)
        if ws is not None:
            try:
                await asyncio.wait_for(ws.send_json(command), timeout=.1)
                return True
            except Exception:
                self.unregister_esp32(agv_id, ws)
                return False
        return self.fleet[agv_id]['mode'] == 'SIMULATED'

    def step_simulated_agvs(self) -> None:
        """Di chuyển AGV ảo dọc theo lộ trình A* đã tính."""
        for agv in self.fleet.values():
            if agv['mode'] != 'SIMULATED' or agv["status"] not in ('MOVING', 'REROUTING'):
                continue
            path: List[Tuple[int, int]] = agv.get("path", [])
            if len(path) > 1 and list(path[0]) == agv['pos']:
                next_cell = path[1]
                agv['estimated_range_m'] += self._simulation_range(next_cell)-self._simulation_range(agv['pos'])
                agv["pos"] = [next_cell[0], next_cell[1]]
                agv['path'] = path[1:]
                if agv["pos"] == agv["goal"]:
                    if 'return_goal' in agv:
                        agv['goal'], agv['return_goal'] = list(agv['return_goal']), list(agv['goal'])
