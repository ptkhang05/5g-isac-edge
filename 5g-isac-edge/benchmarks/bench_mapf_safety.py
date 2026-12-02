"""Benchmark Tang MAPF & Safety (Scenario 3 & Scenario 4 - Multi-Case):
MAPF (Container Yard 20x12):
  - Case 1: Head-on Corridor Swaps (N=2, 4, 8)
  - Case 2: 5 Random Seeds (N=4, 8, 12) - danh gia tinh tong quat
  - Case 3: Dynamic Obstacle Blockade (vat can dot ngot chan hanh lang chinh)
Safety (Scenario 4):
  - Nhieu toc do AGV (1.5, 2.0, 3.0 m/s) & Cong nhan (0.8, 1.2, 1.8 m/s)
"""
import heapq
import os
import sys
import time
from typing import Dict, List, Optional, Set, Tuple
import numpy as np

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "edge_server")))
from fleet_orchestrator import FleetOrchestrator

GridPos = Tuple[int, int]


def space_time_astar(
    orch: FleetOrchestrator,
    start: GridPos,
    goal: GridPos,
    reserved_v: Set[Tuple[int, int, int]],
    reserved_e: Set[Tuple[GridPos, GridPos, int]],
    dyn_obs: Optional[Set[GridPos]] = None,
    max_t: int = 60,
) -> List[GridPos]:
    blocked = orch.static_obstacles | (dyn_obs or set())
    open_heap = [(abs(goal[0] - start[0]) + abs(goal[1] - start[1]), 0, start)]
    came_from: Dict[Tuple[int, GridPos], Optional[Tuple[int, GridPos]]] = {(0, start): None}
    g_score: Dict[Tuple[int, GridPos], int] = {(0, start): 0}

    while open_heap:
        _, t, cur = heapq.heappop(open_heap)
        if cur == goal:
            path = []
            node: Optional[Tuple[int, GridPos]] = (t, cur)
            while node is not None:
                path.append(node[1])
                node = came_from[node]
            path.reverse()
            return path
        if t >= max_t:
            continue

        for dx, dy in ((0, 0), (1, 0), (-1, 0), (0, 1), (0, -1)):
            nxt = (cur[0] + dx, cur[1] + dy)
            nt = t + 1
            if not (0 <= nxt[0] < orch.width and 0 <= nxt[1] < orch.height):
                continue
            if nxt in blocked:
                continue
            if (nxt[0], nxt[1], nt) in reserved_v:
                continue
            if (nxt, cur, nt) in reserved_e:
                continue

            state = (nt, nxt)
            if nt < g_score.get(state, 10**9):
                g_score[state] = nt
                came_from[state] = (t, cur)
                h = abs(goal[0] - nxt[0]) + abs(goal[1] - nxt[1])
                heapq.heappush(open_heap, (nt + h, nt, nxt))
    return [start]


def count_collisions(paths: List[List[GridPos]]) -> int:
    max_len = max(len(p) for p in paths)
    padded = [p + [p[-1]] * (max_len - len(p)) for p in paths]
    collisions = 0
    for t in range(max_len):
        seen = {}
        for idx, p in enumerate(padded):
            pos = p[t]
            if pos in seen:
                collisions += 1
            seen[pos] = idx
            if t > 0:
                for j in range(idx + 1, len(padded)):
                    if padded[idx][t] == padded[j][t - 1] and padded[idx][t - 1] == padded[j][t]:
                        collisions += 1
    return collisions


def eval_methods(orch: FleetOrchestrator, task_sets: List[List[Tuple[GridPos, GridPos]]], dyn_obs: Optional[Set[GridPos]] = None):
    results = {}
    for method in ["Independent A* (Baseline)", "Space-Time A* (Prioritized)", "RHCR-Windowed A* (W=6)"]:
        cols, makespans, times = [], [], []
        for tasks in task_sets:
            t0 = time.perf_counter()
            if method == "Independent A* (Baseline)":
                paths = [orch.plan_path(s, g, dyn_obs) for s, g in tasks]
            elif method == "Space-Time A* (Prioritized)":
                rv, re, paths = set(), set(), []
                for s, g in tasks:
                    p = space_time_astar(orch, s, g, rv, re, dyn_obs=dyn_obs, max_t=60)
                    for t, pos in enumerate(p):
                        rv.add((pos[0], pos[1], t))
                        if t > 0:
                            re.add((p[t - 1], pos, t))
                    paths.append(p)
            else:
                rv, re, paths = set(), set(), []
                for s, g in tasks:
                    p = space_time_astar(orch, s, g, rv, re, dyn_obs=dyn_obs, max_t=40)
                    for t, pos in enumerate(p[:6]):
                        rv.add((pos[0], pos[1], t))
                        if t > 0:
                            re.add((p[t - 1], pos, t))
                    paths.append(p)
            times.append((time.perf_counter() - t0) * 1000.0)
            cols.append(count_collisions(paths))
            makespans.append(max(len(p) for p in paths))
        conflict_free = sum(1 for c in cols if c == 0) / len(cols) * 100.0
        results[method] = (float(np.mean(cols)), conflict_free, float(np.mean(makespans)), float(np.mean(times)))
    return results


def run_mapf_benchmark():
    orch = FleetOrchestrator(width=20, height=12)
    head_on = [
        ((0, 1), (19, 10)), ((19, 10), (0, 1)),
        ((0, 5), (19, 6)), ((19, 6), (0, 5)),
        ((2, 0), (17, 11)), ((17, 11), (2, 0)),
        ((7, 0), (7, 11)), ((12, 11), (12, 0)),
    ]

    print("=== MAPF CASE 1: Head-on Corridor Swaps (20x12) ===")
    print(f"{'AGVs':>4} | {'Method':<28} | {'Collisions':>10} | {'ConflictFree':>12} | {'Makespan':>8} | {'Time(ms)':>8}")
    print("-" * 82)
    for n in [2, 4, 8]:
        res = eval_methods(orch, [head_on[:n]])
        for m, (c, cf, mk, tm) in res.items():
            print(f"{n:>4} | {m:<28} | {c:>10.2f} | {cf:>11.0f}% | {mk:>8.1f} | {tm:>8.2f}")

    # Case 2: 5 Random Seeds
    rng = np.random.default_rng(123)
    free_cells = [
        (x, y)
        for x in range(orch.width)
        for y in range(orch.height)
        if (x, y) not in orch.static_obstacles
    ]
    print("\n=== MAPF CASE 2: 5 Random Seeds (Generalization) ===")
    print(f"{'AGVs':>4} | {'Method':<28} | {'Avg Coll':>10} | {'ConflictFree':>12} | {'Makespan':>8} | {'Time(ms)':>8}")
    print("-" * 82)
    for n in [4, 8, 12]:
        seed_tasks = []
        for _ in range(5):
            idx = rng.choice(len(free_cells), size=2 * n, replace=False)
            starts = [free_cells[i] for i in idx[:n]]
            goals = [free_cells[i] for i in idx[n:]]
            seed_tasks.append(list(zip(starts, goals)))
        res = eval_methods(orch, seed_tasks)
        for m, (c, cf, mk, tm) in res.items():
            print(f"{n:>4} | {m:<28} | {c:>10.2f} | {cf:>11.0f}% | {mk:>8.1f} | {tm:>8.2f}")

    # Case 3: Dynamic Obstacle Blockade
    dyn_obs = {(7, 5), (7, 6), (12, 5), (12, 6)}
    print("\n=== MAPF CASE 3: Dynamic Aisle Blockade (4 AGVs) ===")
    print(f"{'AGVs':>4} | {'Method':<28} | {'Collisions':>10} | {'ConflictFree':>12} | {'Makespan':>8} | {'Time(ms)':>8}")
    print("-" * 82)
    res = eval_methods(orch, [head_on[:4]], dyn_obs=dyn_obs)
    for m, (c, cf, mk, tm) in res.items():
        print(f"{4:>4} | {m:<28} | {c:>10.2f} | {cf:>11.0f}% | {mk:>8.1f} | {tm:>8.2f}")


def run_safety_benchmark():
    print("\n=== BENCHMARK AN TOAN NLOS (Scenario 4 - Multi-Speed) ===")
    print(f"{'v_agv(m/s)':>10} | {'v_wrk(m/s)':>10} | {'Sensor Mode':<24} | {'Detect(m)':>9} | {'TTC(s)':>6} | {'StopDist(m)':>11} | {'Outcome'}")
    print("-" * 96)
    a_brake = 2.5
    t_react = 0.25
    for v_agv, v_wrk in [(1.5, 0.8), (2.0, 1.2), (3.0, 1.8)]:
        closing = v_agv + v_wrk
        d_stop = v_agv * t_react + (v_agv ** 2) / (2.0 * a_brake)
        for mode, det_r in [("Onboard Ultrasonic", 2.0), ("5G-ISAC (NLOS Corner)", 8.0), ("5G-ISAC (Open Yard)", 15.0)]:
            ttc = det_r / closing
            outcome = "COLLISION_RISK" if d_stop >= det_r else ("HARD_BRAKE" if det_r <= 2.5 else "SAFE_REROUTE")
            print(f"{v_agv:>10.1f} | {v_wrk:>10.1f} | {mode:<24} | {det_r:>9.1f} | {ttc:>6.2f} | {d_stop:>11.2f} | {outcome}")


if __name__ == "__main__":
    run_mapf_benchmark()
    run_safety_benchmark()
