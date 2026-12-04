"""Directed service roads and curvature-bounded routes in metres."""

from bisect import bisect_left
import heapq
import math


class Route:
    radius = 8.0

    def __init__(self, points):
        simple = []
        for p in points:
            p = tuple(p)
            if simple and p == simple[-1]:
                continue
            while len(simple) > 1:
                a, b = simple[-2:]
                u = (b[0] - a[0], b[1] - a[1])
                v = (p[0] - b[0], p[1] - b[1])
                if (
                    abs(u[0] * v[1] - u[1] * v[0]) < 1e-8
                    and u[0] * v[0] + u[1] * v[1] > 0
                ):
                    simple.pop()
                else:
                    break
            simple.append(p)
        self.sections = []
        self.ends = []
        self.length = 0.0
        current = simple[0]
        for i in range(1, len(simple) - 1):
            a, b, c = simple[i - 1 : i + 2]
            u = tuple((b[j] - a[j]) / math.dist(a, b) for j in (0, 1))
            v = tuple((c[j] - b[j]) / math.dist(b, c) for j in (0, 1))
            if abs(u[0] * v[0] + u[1] * v[1]) > 1e-6:
                raise ValueError("Route contains a reversal")
            start = tuple(b[j] - self.radius * u[j] for j in (0, 1))
            end = tuple(b[j] + self.radius * v[j] for j in (0, 1))
            if sum((start[j] - current[j]) * u[j] for j in (0, 1)) < -1e-6:
                raise ValueError("Insufficient space for turning radius")
            self._line(current, start)
            center = tuple(start[j] + self.radius * v[j] for j in (0, 1))
            turn = 1 if u[0] * v[1] - u[1] * v[0] > 0 else -1
            self._add(
                (
                    "arc",
                    center,
                    math.atan2(start[1] - center[1], start[0] - center[0]),
                    turn,
                ),
                math.pi * self.radius / 2,
            )
            current = end
        self._line(current, simple[-1])
        if not self.sections:
            raise ValueError("Route requires travel")

    def _add(self, section, length):
        if length > 1e-8:
            self.length += length
            self.sections.append(section)
            self.ends.append(self.length)

    def _line(self, a, b):
        self._add(("line", a, b), math.dist(a, b))

    def pose(self, distance):
        distance = max(0.0, min(self.length, distance))
        i = min(bisect_left(self.ends, distance), len(self.sections) - 1)
        section = self.sections[i]
        s = distance - (self.ends[i - 1] if i else 0.0)
        if section[0] == "line":
            a, b = section[1:]
            angle = math.atan2(b[1] - a[1], b[0] - a[0])
            return a[0] + s * math.cos(angle), a[1] + s * math.sin(angle), angle, 0.0
        center, angle, turn = section[1:]
        angle += turn * s / self.radius
        return (
            center[0] + self.radius * math.cos(angle),
            center[1] + self.radius * math.sin(angle),
            angle + turn * math.pi / 2,
            turn / self.radius,
        )

    def samples(self, start=0.0, step=2.0):
        return [
            [self.pose(s)[0], self.pose(s)[1]]
            for s in [
                start + i * step
                for i in range(max(0, int((self.length - start) / step)))
            ]
        ] + [list(self.pose(self.length)[:2])]


class YardMap:
    width, height = 160, 100
    lane_width = 8.0

    def __init__(self, scale=1.0):
        if scale not in (0.75, 1.0):
            raise ValueError("Supported layout scales: 0.75 or 1.0")
        self.nodes = {}
        self.edges = {}
        self.roads = []
        xs = [20.0, 60.0, 100.0, 140.0]
        ys = [8.0, 20.0, 28.0, 44.0, 72.0, 80.0, 92.0]
        for x in xs:
            for y in ys:
                self._node(f"N{x:g}_{y:g}", (x, y))
        self.stations = {
            "Q1": dict(id="Q1", name="Quay crane 1", kind="quay", pos=[40.0, 8.0]),
            "Q2": dict(id="Q2", name="Quay crane 2", kind="quay", pos=[120.0, 8.0]),
            "Y1": dict(id="Y1", name="Yard crane 1", kind="yard", pos=[40.0, 92.0]),
            "Y2": dict(id="Y2", name="Yard crane 2", kind="yard", pos=[120.0, 92.0]),
            "C1": dict(id="C1", name="Charger 1", kind="charger", pos=[72.0, 44.0]),
            "C2": dict(id="C2", name="Charger 2", kind="charger", pos=[88.0, 44.0]),
        }
        for key, station in self.stations.items():
            self._node(key, station["pos"])
        for y, direction in [
            (8, 1),
            (20, 1),
            (28, -1),
            (44, 1),
            (72, 1),
            (80, -1),
            (92, -1),
        ]:
            keys = [
                key
                for key, (x, ny) in self.nodes.items()
                if ny == y and (y != 44 or 60 <= x <= 100)
            ]
            keys.sort(key=lambda key: self.nodes[key][0], reverse=direction < 0)
            self._connect(keys)
        for x, direction in [(20, -1), (60, 1), (100, -1), (140, 1)]:
            keys = [key for key, (nx, y) in self.nodes.items() if nx == x]
            keys.sort(key=lambda key: self.nodes[key][1], reverse=direction < 0)
            self._connect(keys)
        self.blocks = [
            dict(x=28, y=40, width=20, height=20),
            dict(x=112, y=40, width=20, height=20),
            dict(x=72, y=54, width=16, height=10),
        ]
        self.junctions = [
            dict(id=key, pos=list(pos))
            for key, pos in self.nodes.items()
            if key.startswith("N")
            and len(self.edges[key]) + sum(key in e for e in self.edges.values()) > 2
        ]

        self.width, self.height = 160 * scale, 100 * scale
        self.nodes = {key: (x * scale, y * scale) for key, (x, y) in self.nodes.items()}
        for station in self.stations.values():
            station["pos"] = [v * scale for v in station["pos"]]
        for road in self.roads:
            road["start"] = [v * scale for v in road["start"]]
            road["end"] = [v * scale for v in road["end"]]
        for targets in self.edges.values():
            for key in targets:
                targets[key] *= scale
        for block in self.blocks:
            for key in ("x", "y", "width", "height"):
                block[key] *= scale
        for junction in self.junctions:
            junction["pos"] = [v * scale for v in junction["pos"]]

    def _node(self, key, pos):
        self.nodes[key] = tuple(pos)
        self.edges[key] = {}

    def _connect(self, keys):
        for a, b in zip(keys, keys[1:]):
            self.edges[a][b] = math.dist(self.nodes[a], self.nodes[b])
            self.roads.append(
                dict(
                    id=a + ">" + b,
                    start=list(self.nodes[a]),
                    end=list(self.nodes[b]),
                    width=self.lane_width,
                    speed_limit_mps=3.0,
                )
            )

    def plan(self, start, goal, closed=None, blocked=None, heading=None):
        if start == goal:
            return [start]
        closed, blocked = closed or set(), blocked or set()
        # State includes distance since the last turn, to prohibit tiny zigzags.
        initial = (start, heading, 16.0)
        queue = [(0.0, 0, initial)]
        cost = {initial: 0.0}
        parent = {}
        serial = 0
        while queue:
            g, _, state = heapq.heappop(queue)
            if g != cost[state]:
                continue
            node, direction, since = state
            if node == goal and since >= 8:
                route = [node]
                while state in parent:
                    state = parent[state]
                    route.append(state[0])
                return list(reversed(route))
            for nxt, length in self.edges[node].items():
                if (node, nxt) in closed or (nxt in blocked and nxt != goal):
                    continue
                a, b = self.nodes[node], self.nodes[nxt]
                new_direction = (
                    round((b[0] - a[0]) / length),
                    round((b[1] - a[1]) / length),
                )
                turning = direction is not None and direction != new_direction
                if turning and (
                    since < 16
                    or direction[0] * new_direction[0] + direction[1] * new_direction[1]
                    != 0
                ):
                    continue
                new = (
                    nxt,
                    new_direction,
                    min(16.0, length if turning else since + length),
                )
                new_cost = g + length
                if new_cost < cost.get(new, math.inf):
                    cost[new] = new_cost
                    parent[new] = state
                    serial += 1
                    heapq.heappush(queue, (new_cost, serial, new))
        return []

    def resources(self, nodes):
        return {
            f"{self.nodes[n][0]:g}:"
            + (
                "north"
                if self.nodes[n][1] <= 28
                else "south"
                if self.nodes[n][1] >= 72
                else "charge"
            )
            for n in nodes
            if n.startswith("N")
        }

    def drivable(self, x, y):
        for road in self.roads:
            a, b = road["start"], road["end"]
            if (
                min(a[0], b[0]) - 4 <= x <= max(a[0], b[0]) + 4
                and min(a[1], b[1]) - 4 <= y <= max(a[1], b[1]) + 4
            ):
                return True
        return any(
            abs(x - j["pos"][0]) <= 12 and abs(y - j["pos"][1]) <= 12
            for j in self.junctions
        )

    def snapshot(self):
        return dict(
            width=self.width,
            height=self.height,
            units="m",
            roads=self.roads,
            blocks=self.blocks,
            junctions=self.junctions,
            stations=list(self.stations.values()),
        )
