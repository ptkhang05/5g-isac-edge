"""Thuật toán tìm đường Space-Time A* (Prioritized Multi-AGV) trên bản đồ lưới bãi container 2D."""
import heapq
import math
import time
from typing import Dict, List, Optional, Set, Tuple

GridPos = Tuple[int, int]


class FleetOrchestrator:
    def __init__(self, width: int = 20, height: int = 12, horizon: int = 60,
                 budget_s: float = 0.1):
        if any(not isinstance(n, int) or isinstance(n, bool) or n <= 0 for n in (width, height, horizon)):
            raise ValueError('Grid dimensions and horizon must be positive integers')
        if not math.isfinite(budget_s) or budget_s <= 0:
            raise ValueError('Planner budget must be finite and positive')
        self.width = width
        self.height = height
        self.horizon = horizon
        self.budget_s = budget_s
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
        """Return a complete route, or [] if blocked, out of horizon or timed out."""
        try:
            return self._space_time_astar(start, goal, dynamic_obstacles or set(), set(), set(),
                                         deadline=time.perf_counter()+self.budget_s)
        except TimeoutError:
            return []

    def plan_fleet(
        self,
        fleet_tasks: Dict[str, Tuple[GridPos, GridPos]],
        dynamic_obstacles: Optional[Set[GridPos]] = None,
    ) -> Dict[str, List[GridPos]]:
        """Bounded prioritized planning with held goals; complete fleet or {}.

        Reservations describe point agents on synchronous grid steps, not
        continuous robot footprints. A partial failure must not move any AGV.
        """
        dyn = dynamic_obstacles or set()
        reserved_v: Set[Tuple[int, int, int]] = set()
        reserved_e: Set[Tuple[GridPos, GridPos, int]] = set()
        paths: Dict[str, List[GridPos]] = {}

        starts = [s for s, _ in fleet_tasks.values()]
        goals = [g for _, g in fleet_tasks.values()]
        if len(set(starts)) != len(starts) or len(set(goals)) != len(goals):
            return {}
        deadline = time.perf_counter()+self.budget_s
        try:
            for agv_id, (start, goal) in fleet_tasks.items():
                path = self._space_time_astar(start, goal, dyn, reserved_v, reserved_e, deadline=deadline)
                if not path:
                    return {}
                for t in range(self.horizon+1):
                    pos = path[min(t, len(path)-1)]
                    reserved_v.add((pos[0], pos[1], t))
                    if t > 0:
                        reserved_e.add((path[min(t-1, len(path)-1)], pos, t))
                paths[agv_id] = path
        except TimeoutError:
            return {}
        return paths

    def _space_time_astar(
        self,
        start: GridPos,
        goal: GridPos,
        dynamic_obstacles: Set[GridPos],
        reserved_v: Set[Tuple[int, int, int]],
        reserved_e: Set[Tuple[GridPos, GridPos, int]],
        max_t: Optional[int] = None,
        deadline: Optional[float] = None,
    ) -> List[GridPos]:
        max_t = self.horizon if max_t is None else max_t
        deadline = time.perf_counter()+self.budget_s if deadline is None else deadline
        blocked = self.static_obstacles | dynamic_obstacles
        if start in blocked or goal in blocked or (start[0], start[1], 0) in reserved_v:
            return []
        if any(not (0 <= p[0] < self.width and 0 <= p[1] < self.height) for p in (start, goal)):
            return []
        last_goal_visit = max((t for x, y, t in reserved_v if (x, y) == goal), default=-1)

        open_heap: List[Tuple[int, int, GridPos]] = [
            (abs(goal[0] - start[0]) + abs(goal[1] - start[1]), 0, start)
        ]
        came_from: Dict[Tuple[int, GridPos], Optional[Tuple[int, GridPos]]] = {(0, start): None}
        g_score: Dict[Tuple[int, GridPos], int] = {(0, start): 0}

        while open_heap:
            if time.perf_counter() >= deadline:
                raise TimeoutError
            _, t, current = heapq.heappop(open_heap)
            if current == goal and t > last_goal_visit:
                return self._reconstruct(came_from, (t, current))
            if t >= max_t:
                continue

            moves = ((0, 0), (1, 0), (-1, 0), (0, 1), (0, -1))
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

        return []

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
