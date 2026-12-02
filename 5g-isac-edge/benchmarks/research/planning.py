"""Discrete point-agent reference planners. CBS source: Sharon et al. (2015).

No claim of upstream EECBS/RHCR equivalence or continuous-robot safety.
"""
import heapq
import hashlib
import itertools
import json
import math
from pathlib import Path
import sys
import time
import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from edge_server.fleet_orchestrator import FleetOrchestrator
from legacy_runtime import LegacyFleetOrchestrator


def conflicts(paths):
    if not paths or any(not p for p in paths):
        return []
    found = []
    for t in range(max(map(len, paths))):
        for i in range(len(paths)):
            for j in range(i+1, len(paths)):
                a, b = paths[i][min(t, len(paths[i])-1)], paths[j][min(t, len(paths[j])-1)]
                if a == b:
                    found.append((t, i, j, 'vertex', a, b))
                elif t:
                    ap = paths[i][min(t-1, len(paths[i])-1)]
                    bp = paths[j][min(t-1, len(paths[j])-1)]
                    if a == bp and b == ap:
                        found.append((t, i, j, 'edge', ap, a))
    return found


def audit_paths(paths, tasks, blocked, width, height):
    valid = len(paths) == len(tasks) and bool(paths) and all(paths)
    if valid:
        for path, (start, goal) in zip(paths, tasks):
            valid &= path[0] == start and path[-1] == goal
            valid &= all(0 <= x < width and 0 <= y < height and (x, y) not in blocked for x, y in path)
            valid &= all(abs(a[0]-b[0])+abs(a[1]-b[1]) <= 1 for a, b in zip(path, path[1:]))
    count = len(conflicts(paths))
    return dict(success=bool(valid and count == 0), collisions=count,
                makespan=max((len(p)-1 for p in paths), default=0),
                sum_cost=sum(max(0, len(p)-1) for p in paths), valid=bool(valid))


def astar(start, goal, blocked, width, height, vertices, edges, horizon, deadline):
    if start in blocked or goal in blocked or (0, start) in vertices:
        return None
    if any(not (0 <= p[0] < width and 0 <= p[1] < height) for p in (start, goal)):
        return None
    latest_goal = max((t for t, p in vertices if p == goal), default=-1)
    # A path ends only once staying at the goal is safe for the whole horizon.
    latest_goal = max(latest_goal, max((t for t, a, b in edges if a == goal and b == goal), default=-1))
    heap = [(abs(goal[0]-start[0])+abs(goal[1]-start[1]), 0, start)]
    parent = {(0, start): None}
    while heap:
        if time.perf_counter() >= deadline:
            raise TimeoutError
        _, t, p = heapq.heappop(heap)
        if p == goal and t >= latest_goal:
            result, node = [], (t, p)
            while node is not None:
                result.append(node[1])
                node = parent[node]
            return result[::-1]
        if t == horizon:
            continue
        for dx, dy in ((0, 0), (1, 0), (-1, 0), (0, 1), (0, -1)):
            q, nt = (p[0]+dx, p[1]+dy), t+1
            if not (0 <= q[0] < width and 0 <= q[1] < height):
                continue
            if q in blocked or (nt, q) in vertices or (nt, p, q) in edges:
                continue
            if (nt, q) not in parent:
                parent[(nt, q)] = (t, p)
                heapq.heappush(heap, (nt+abs(goal[0]-q[0])+abs(goal[1]-q[1]), nt, q))
    return None


def prioritized(tasks, blocked, width, height, horizon=60, budget_s=1.):
    if not math.isfinite(budget_s) or budget_s <= 0:
        raise ValueError('budget_s must be finite positive')
    vertices, edges, paths = set(), set(), []
    deadline = time.perf_counter()+budget_s
    try:
        for start, goal in tasks:
            path = astar(start, goal, blocked, width, height, vertices, edges, horizon, deadline)
            if path is None:
                return dict(status='infeasible', paths=[])
            for t in range(horizon+1):
                p = path[min(t, len(path)-1)]
                vertices.add((t, p))
                if t:
                    prev = path[min(t-1, len(path)-1)]
                    edges.add((t, p, prev))  # forbid the reverse edge
            paths.append(path)
    except TimeoutError:
        return dict(status='timeout', paths=[])
    return dict(status='ok', paths=paths)


def cbs(tasks, blocked, width, height, horizon=60, budget_s=1.):
    if not math.isfinite(budget_s) or budget_s <= 0:
        raise ValueError('budget_s must be finite positive')
    deadline = time.perf_counter()+budget_s
    serial = itertools.count()
    constraints = [(set(), set()) for _ in tasks]
    try:
        paths = [astar(s, g, blocked, width, height, set(), set(), horizon, deadline) for s, g in tasks]
        if any(p is None for p in paths):
            return dict(status='infeasible', paths=[])
        heap = [(sum(len(p)-1 for p in paths), next(serial), constraints, paths)]
        while heap:
            if time.perf_counter() >= deadline:
                raise TimeoutError
            _, _, constraints, paths = heapq.heappop(heap)
            clashes = conflicts(paths)
            if not clashes:
                return dict(status='ok', paths=paths)
            t, i, j, kind, a, b = clashes[0]
            for agent in (i, j):
                child = [(set(v), set(e)) for v, e in constraints]
                if kind == 'vertex':
                    child[agent][0].add((t, a))
                else:
                    child[agent][1].add((t, a, b) if agent == i else (t, b, a))
                route = astar(*tasks[agent], blocked, width, height, *child[agent], horizon, deadline)
                if route is not None:
                    revised = paths.copy()
                    revised[agent] = route
                    heapq.heappush(heap, (sum(len(p)-1 for p in revised), next(serial), child, revised))
    except TimeoutError:
        return dict(status='timeout', paths=[])
    return dict(status='infeasible', paths=[])


def run(seeds, smoke=False, budget_s=1.):
    # Import/setup and one small search per candidate excluded from timings.
    for solver in (prioritized, cbs):
        solver([((0, 0), (2, 0)), ((2, 0), (0, 0))], set(), 3, 2)
    for seed in seeds:
        rng = np.random.default_rng(np.random.SeedSequence([300, seed]))
        base = FleetOrchestrator()
        free = [(x, y) for x in range(20) for y in range(12) if (x, y) not in base.static_obstacles]
        cases = [('head_on', [((0, 5), (19, 5)), ((19, 5), (0, 5))], base.static_obstacles, 20, 12),
                 ('goal_blocking', [((0, 0), (1, 0)), ((3, 0), (0, 0))], set(), 4, 2),
                 ('impossible', [((0, 0), (1, 0)), ((1, 0), (0, 0))], set(), 2, 1)]
        for n in ([4] if smoke else [4, 8, 12]):
            pick = rng.choice(len(free), 2*n, replace=False)
            tasks = list(zip([free[i] for i in pick[:n]], [free[i] for i in pick[n:]]))
            cases.append((f'yard_random_{n}', tasks, base.static_obstacles, 20, 12))
            if not smoke:
                blocked = base.static_obstacles | {(7, 5), (7, 6), (12, 5), (12, 6)}
                # Keep tasks valid; blockade is part of the initial replanning snapshot.
                if all(s not in blocked and g not in blocked for s, g in tasks):
                    cases.append((f'blockade_{n}', tasks, blocked, 20, 12))
        for name, tasks, blocked, w, h in cases:
            digest = hashlib.sha256(json.dumps([tasks, sorted(blocked), w, h]).encode()).hexdigest()
            for method in rng.permutation(['legacy_runtime', 'runtime_current', 'prioritized_hold', 'cbs_bounded']):
                begin = time.perf_counter()
                if method in ('runtime_current', 'legacy_runtime'):
                    orch = (FleetOrchestrator if method == 'runtime_current' else LegacyFleetOrchestrator)(w, h)
                    orch.static_obstacles = set(blocked)
                    routes = orch.plan_fleet({str(i): task for i, task in enumerate(tasks)})
                    result = dict(status='ok' if len(routes)==len(tasks) else 'infeasible', paths=list(routes.values()))
                else:
                    solver = cbs if method == 'cbs_bounded' else prioritized
                    result = solver(tasks, blocked, w, h, budget_s=budget_s)
                ms = (time.perf_counter()-begin)*1000
                score = audit_paths(result['paths'], tasks, blocked, w, h)
                if result['status'] == 'ok' and not score['success']:
                    result['status'] = 'invalid_plan'
                # Conditional costs; failed plans never look better because cost=0.
                if not score['success']:
                    score['makespan'] = score['sum_cost'] = None
                yield dict(suite='planning', scenario=name, profile='point_grid', method=str(method), seed=seed,
                           dataset_hash=digest, status=result['status'], compute_ms=ms,
                           budget_exceeded=int(ms > budget_s*1000), **score)
