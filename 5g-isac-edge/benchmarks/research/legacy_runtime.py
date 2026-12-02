"""Frozen pre-integration runtime baselines for reproducible before/after trials.

Copied from repository commit 6bbd103f5a9de8b14615ba21abc83170387b67f5.
Only class names changed. These historical policies are not used by the app.
"""
"""Thuật toán tìm đường Space-Time A* (Prioritized Multi-AGV) trên bản đồ lưới bãi container 2D."""
import heapq
from typing import Dict, List, Optional, Set, Tuple

GridPos = Tuple[int, int]


class LegacyFleetOrchestrator:
    def __init__(self, width: int = 20, height: int = 12):
        self.width = width
        self.height = height
        # Các block container tĩnh trong bãi (x, y)
        self.static_obstacles: Set[GridPos] = set()
        for bx in (4, 5, 9, 10, 14, 15):
            for by in (2, 3, 4, 7, 8, 9):
                self.static_obstacles.add((bx, by))

    def plan_path(
        self,
        start: GridPos,
        goal: GridPos,
        dynamic_obstacles: Optional[Set[GridPos]] = None,
    ) -> List[GridPos]:
        """Tìm đường ngắn nhất cho 1 AGV (giữ tương thích ngược)."""
        return self._space_time_astar(start, goal, dynamic_obstacles or set(), set(), set())

    def plan_fleet(
        self,
        fleet_tasks: Dict[str, Tuple[GridPos, GridPos]],
        dynamic_obstacles: Optional[Set[GridPos]] = None,
    ) -> Dict[str, List[GridPos]]:
        """Lập lộ trình Space-Time A* đa AGV không va chạm (vertex + edge-swap reservation)."""
        dyn = dynamic_obstacles or set()
        reserved_v: Set[Tuple[int, int, int]] = set()
        reserved_e: Set[Tuple[GridPos, GridPos, int]] = set()
        paths: Dict[str, List[GridPos]] = {}

        for agv_id, (start, goal) in fleet_tasks.items():
            path = self._space_time_astar(start, goal, dyn, reserved_v, reserved_e)
            for t, pos in enumerate(path):
                reserved_v.add((pos[0], pos[1], t))
                if t > 0:
                    reserved_e.add((path[t - 1], pos, t))
            paths[agv_id] = path
        return paths

    def _space_time_astar(
        self,
        start: GridPos,
        goal: GridPos,
        dynamic_obstacles: Set[GridPos],
        reserved_v: Set[Tuple[int, int, int]],
        reserved_e: Set[Tuple[GridPos, GridPos, int]],
        max_t: int = 60,
    ) -> List[GridPos]:
        blocked = (self.static_obstacles | dynamic_obstacles) - {start}
        if goal in blocked:
            return [start]

        open_heap: List[Tuple[int, int, GridPos]] = [
            (abs(goal[0] - start[0]) + abs(goal[1] - start[1]), 0, start)
        ]
        came_from: Dict[Tuple[int, GridPos], Optional[Tuple[int, GridPos]]] = {(0, start): None}
        g_score: Dict[Tuple[int, GridPos], int] = {(0, start): 0}

        while open_heap:
            _, t, current = heapq.heappop(open_heap)
            if current == goal:
                return self._reconstruct(came_from, (t, current))
            if t >= max_t:
                continue

            moves = ((0, 0), (1, 0), (-1, 0), (0, 1), (0, -1)) if reserved_v else ((1, 0), (-1, 0), (0, 1), (0, -1))
            for dx, dy in moves:
                nxt = (current[0] + dx, current[1] + dy)
                nt = t + 1
                if not (0 <= nxt[0] < self.width and 0 <= nxt[1] < self.height):
                    continue
                if nxt in blocked:
                    continue
                if (nxt[0], nxt[1], nt) in reserved_v:
                    continue
                if (nxt, current, nt) in reserved_e:
                    continue

                state = (nt, nxt)
                if nt < g_score.get(state, 10**9):
                    came_from[state] = (t, current)
                    g_score[state] = nt
                    h = abs(goal[0] - nxt[0]) + abs(goal[1] - nxt[1])
                    heapq.heappush(open_heap, (nt + h, nt, nxt))

        return [start]

    @staticmethod
    def _reconstruct(
        came_from: Dict[Tuple[int, GridPos], Optional[Tuple[int, GridPos]]],
        goal_state: Tuple[int, GridPos],
    ) -> List[GridPos]:
        path: List[GridPos] = []
        cur: Optional[Tuple[int, GridPos]] = goal_state
        while cur is not None:
            path.append(cur[1])
            cur = came_from[cur]
        path.reverse()
        return path


"""Giám sát an toàn URLLC: tính Time-to-Collision (TTC) và phát lệnh phanh khẩn cấp."""
from typing import Dict, List


class LegacySafetyMonitor:
    def __init__(self, critical_dist_m: float = 2.5, critical_ttc_s: float = 1.5):
        self.critical_dist_m = critical_dist_m
        self.critical_ttc_s = critical_ttc_s

    def evaluate(
        self,
        agvs: Dict[str, Dict],
        isac_tracks: List[Dict],
        isac_enabled: bool = True,
    ) -> List[Dict]:
        """Trả về danh sách cảnh báo va chạm theo thời gian thực."""
        alerts: List[Dict] = []
        if not isac_enabled:
            # Khi tắt ISAC, hệ thống hạ tầng mù với non-cooperative targets (chỉ dựa vào cảm biến tầm ngắn trên xe)
            return alerts

        for agv_id, agv in agvs.items():
            agv_range = agv.get("estimated_range_m", 12.0)
            for trk in isac_tracks:
                if not trk.get("confirmed"):
                    continue
                dist = abs(trk["range_m"] - agv_range)
                # Bỏ qua chính bản thân AGV (nếu trùng range)
                if dist < 0.4:
                    continue

                closing_v = max(0.0, abs(trk["velocity_mps"]))
                ttc = dist / closing_v if closing_v > 0.1 else 99.0

                if dist < self.critical_dist_m or ttc < self.critical_ttc_s:
                    alerts.append(
                        {
                            "agv_id": agv_id,
                            "track_id": trk["track_id"],
                            "severity": "CRITICAL",
                            "distance_m": round(dist, 2),
                            "ttc_s": round(ttc, 2),
                            "action": "EMERGENCY_STOP_OR_REROUTE",
                        }
                    )
        return alerts
