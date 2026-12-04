"""Deterministic, synthetic terminal operations, independent of RF/hardware control.

All dimensions and energy/service parameters are configurable prototype assumptions.
Traffic reserves swept route corridors and permits concurrent disjoint routes.
"""

from collections import deque
from dataclasses import dataclass, field
import math
import random

from edge_server.yard_geometry import footprint, overlaps, rectangle, braking_distance
from edge_server.yard_map import YardMap, Route


@dataclass
class Vehicle:
    id: str
    node: str
    x: float
    y: float
    heading: float = 0.0
    speed: float = 0.0
    length: float = 7.0
    width: float = 2.5
    battery: float = 80.0
    loaded: bool = False
    phase: str = "IDLE"
    reason: str = "Ready"
    completed: int = 0
    distance: float = 0.0
    energy: float = 0.0
    wait: float = 0.0
    total_wait: float = 0.0
    timer: float = 0.0
    job_started: float = 0.0
    goal: str = ""
    route: object = None
    nodes: list = field(default_factory=list)
    progress: float = 0.0
    observed_stop: float = math.inf


class YardSimulation:
    dt = 0.05

    def __init__(self, seed=42, obstacles=True, layout_scale=1.0):
        self.seed = seed
        self.random = random.Random(seed)
        self.pedestrian_phase_s = 0.0
        self.layout_scale = layout_scale
        self.map = YardMap(scale=layout_scale)
        self.time = 0.0
        self.steps = 0
        self.completed = 0
        self.crashed = False
        self.halt_reason = ""
        self.obstacles_enabled = obstacles
        self.obstacles = {}
        self.closed = set()
        self.events = deque(maxlen=2000)
        self.pending_events = []
        self.event_id = 0
        self.jobs = deque(maxlen=2000)
        self.reservations = {}
        self.corridor_cache = {}
        self.crossing_phase = (
            0.0  # Start with a clear crossing; deterministic phase thereafter.
        )
        self.enabled = True
        self.vehicles = {
            f"AGV-0{i}": Vehicle(
                f"AGV-0{i}",
                f"Q{i}",
                *self.map.nodes[f"Q{i}"],
                battery=24.0 if i == 1 else 80.0,
            )
            for i in (1, 2)
        }
        self.observations = {key: [] for key in self.vehicles}
        self.sensor_queue = {key: deque() for key in self.vehicles}
        self.config = dict(
            seed=seed,
            layout_scale=layout_scale,
            yard_width_m=self.map.width,
            yard_height_m=self.map.height,
            fixed_dt_s=self.dt,
            length_m=7,
            width_m=2.5,
            unloaded_speed_mps=3,
            loaded_speed_mps=2,
            turn_speed_mps=1.5,
            acceleration_mps2=0.5,
            service_braking_mps2=0.8,
            emergency_braking_mps2=1.5,
            turn_radius_m=8,
            sensor_range_m=35,
            local_range_m=2,
            local_speed_mps=0.8,
            sensor_period_s=0.2,
            sensor_delay_s=0.15,
            dropout_probability=0.05,
            position_noise_std_m=0.08,
            motion_envelope_s=3,
            velocity_smoothing_alpha=0.4,
            service_time_s=15,
            charging_percent_per_s=0.3,
            idle_percent_per_s=0.001,
            unloaded_percent_per_m=0.012,
            loaded_percent_per_m=0.018,
            initial_battery_pct={"AGV-01": 24.0, "AGV-02": 80.0},
            charge_threshold_pct=30,
            charge_target_pct=90,
            simulated_pedestrian_period_s=90,
            pedestrian_phase_s=0,
            crossing_policy="Signal interlock: pedestrians wait for occupied crossing; vehicles yield on pedestrian green",
            traffic_policy="Concurrent disjoint corridors; shared sections reserved",
            assumptions="Synthetic prototype; not calibrated to a terminal or vehicle",
            hardware_control=False,
            obstacles=obstacles,
        )

    def event(self, kind, car=None, detail=""):
        self.event_id += 1
        item = dict(
            sequence=self.event_id,
            sim_time_s=round(self.time, 3),
            kind=kind,
            agv_id=car.id if car else "",
            detail=detail,
        )
        self.events.append(item)
        self.pending_events.append(dict(item))

    def set_obstacle(self, key, x, y):
        self.obstacles[key] = dict(
            id=key, x=float(x), y=float(y), width=1.0, height=1.0
        )

    def set_closure(self, edge, closed):
        if edge[0] not in self.map.edges or edge[1] not in self.map.edges[edge[0]]:
            raise ValueError("Unknown directed lane")
        if closed:
            self.closed.add(tuple(edge))
        else:
            self.closed.discard(tuple(edge))
        # An occupied corridor is drained before a closure becomes effective.
        # Never teleport a moving vehicle to a graph node to replan.
        self.event("LANE_CLOSURE" if closed else "LANE_REOPEN", detail=">".join(edge))

    def _scene(self):
        scene = list(self.obstacles.values())
        if self.obstacles_enabled:
            phase = self.crossing_phase % 90
            x = (
                52.0
                if phase < 35 or phase >= 82
                else 52.0 + (phase - 35) * 16 / 12
                if phase < 47
                else 68.0
                if phase < 70
                else 68.0 - (phase - 70) * 16 / 12
            )
            scene.append(
                dict(
                    id="pedestrian",
                    x=x * self.layout_scale,
                    y=64.0 * self.layout_scale,
                    width=0.7,
                    height=0.7,
                )
            )
        return scene

    def _visible(self, car, obstacle):
        # Static container occlusion. World truth enters only this sensor and collision evaluator.
        for i in range(1, 25):
            x = car.x + (obstacle["x"] - car.x) * i / 25
            y = car.y + (obstacle["y"] - car.y) * i / 25
            if any(
                b["x"] <= x <= b["x"] + b["width"]
                and b["y"] <= y <= b["y"] + b["height"]
                for b in self.map.blocks
            ):
                return False
        return True

    def _sense(self, car, scene, enabled):
        if self.steps % 4 == 0 or not enabled:
            observed = []
            for obstacle in scene:
                distance = math.dist((car.x, car.y), (obstacle["x"], obstacle["y"]))
                # Near-field range is clearance from the physical body, not its centre.
                dx = obstacle["x"] - car.x
                dy = obstacle["y"] - car.y
                along = dx * math.cos(car.heading) + dy * math.sin(car.heading)
                across = -dx * math.sin(car.heading) + dy * math.cos(car.heading)
                clearance = math.hypot(
                    max(0, abs(along) - car.length / 2),
                    max(0, abs(across) - car.width / 2),
                )
                if (distance <= 35 if enabled else clearance <= 2) and self._visible(
                    car, obstacle
                ):
                    if enabled and self.random.random() < 0.05:
                        continue
                    noise = 0.08 if enabled else 0.0
                    observed.append(
                        dict(
                            obstacle,
                            x=obstacle["x"] + self.random.gauss(0, noise),
                            y=obstacle["y"] + self.random.gauss(0, noise),
                            measured_at=self.time,
                        )
                    )
            self.sensor_queue[car.id].append(
                (self.time + (0.15 if enabled else 0), observed)
            )
        queue = self.sensor_queue[car.id]
        while queue and queue[0][0] <= self.time + 1e-8:
            _, measurements = queue.popleft()
            retained = {o["id"]: o for o in self.observations[car.id]}
            for measurement in measurements:
                previous = retained.get(measurement["id"])
                delta = (
                    measurement["measured_at"] - previous["measured_at"]
                    if previous
                    else 0
                )
                for coordinate, velocity in [("x", "vx"), ("y", "vy")]:
                    estimate = (
                        (measurement[coordinate] - previous[coordinate]) / delta
                        if delta > 1e-8
                        else 0
                    )
                    # Velocity comes from measurements, never from the scene's true motion.
                    estimate = max(-2.5, min(2.5, estimate))
                    measurement[velocity] = 0.4 * estimate + 0.6 * (
                        previous.get(velocity, 0) if previous else 0
                    )
                retained[measurement["id"]] = measurement
            self.observations[car.id] = list(retained.values())
        self.observations[car.id] = [
            o for o in self.observations[car.id] if self.time - o["measured_at"] <= 0.5
        ]

    def _obstacle_distance(self, car):
        if not car.route:
            return math.inf
        # Only measured observations are used. Path corridor is swept by the vehicle body.
        envelopes = []
        for observation in self.observations[car.id]:
            horizon = 3.0 + self.time - observation["measured_at"]
            dx = observation.get("vx", 0) * horizon
            dy = observation.get("vy", 0) * horizon
            envelopes.append(
                rectangle(
                    observation["x"] + dx / 2,
                    observation["y"] + dy / 2,
                    observation["width"] + abs(dx) + 1.0,
                    observation["height"] + abs(dy) + 1.0,
                )
            )
        # Signal-controlled crossing is map infrastructure, not a radio observation.
        phase = self.crossing_phase % 90
        if self.obstacles_enabled and (35 <= phase < 47 or 70 <= phase < 82):
            envelopes.append(
                rectangle(
                    60 * self.layout_scale,
                    64 * self.layout_scale,
                    16 * self.layout_scale,
                    2,
                )
            )
        if not envelopes:
            return math.inf
        nearest = math.inf
        for s in range(0, 81):
            distance = s * 0.5
            if car.progress + distance > car.route.length:
                break
            pose = car.route.pose(car.progress + distance)
            body = footprint(car, margin=0.45, pose=pose[:3])
            if any(overlaps(body, envelope) for envelope in envelopes):
                nearest = distance
                break
        return nearest

    @staticmethod
    def _corridor(route):
        # Conservative 1 m occupancy cells covering the swept 7 x 2.5 m body.
        # Half-metre path sampling plus margin protects between samples.
        cells = set()
        for step in range(math.ceil(route.length * 2) + 1):
            x, y, angle, _ = route.pose(min(route.length, step * 0.5))
            c, s = abs(math.cos(angle)), abs(math.sin(angle))
            hx, hy = 3.5 * c + 1.25 * s + 0.7, 3.5 * s + 1.25 * c + 0.7
            for ix in range(math.floor(x - hx), math.ceil(x + hx) + 1):
                for iy in range(math.floor(y - hy), math.ceil(y + hy) + 1):
                    cells.add((ix, iy))
        return cells

    def _request(self, car, goal):
        car.goal = goal
        car.wait += self.dt
        car.total_wait += self.dt
        blocked = {
            v.node for v in self.vehicles.values() if v.id != car.id and not v.route
        }
        if goal in blocked:
            car.reason = "Waiting for destination slot"
            return
        direction = (round(math.cos(car.heading)), round(math.sin(car.heading)))
        nodes = self.map.plan(
            car.node, goal, closed=self.closed, blocked=blocked, heading=direction
        )
        if len(nodes) < 2:
            car.reason = "NO_PATH: directed lanes, closures or occupied station"
            return
        route = Route([self.map.nodes[n] for n in nodes])
        key = tuple(nodes)
        if key not in self.corridor_cache:
            self.corridor_cache[key] = self._corridor(route)
        corridor = self.corridor_cache[key]
        occupied = (
            set().union(
                *(cells for key, cells in self.reservations.items() if key != car.id)
            )
            if self.reservations
            else set()
        )
        if corridor & occupied:
            car.reason = "Waiting for shared road section"
            return
        # Reserve physical swept cells, allowing disjoint routes to travel concurrently.
        self.reservations[car.id] = corridor
        car.route = route
        car.nodes = nodes
        car.progress = 0.0
        car.wait = 0.0
        car.reason = "Following reserved route"
        self.event("ROUTE_RESERVED", car, goal)

    def _station(self, car):
        index = car.id[-1]
        if car.phase == "IDLE":
            if car.battery < 30:
                car.phase = "TO_CHARGER"
            elif car.node == f"Q{index}":
                car.phase = "LOADING"
                car.timer = 15.0
                car.job_started = self.time
                self.event("LOADING", car)
            else:
                car.phase = "TO_PICKUP"
        if car.phase == "TO_CHARGER":
            self._request(car, f"C{index}")
        elif car.phase == "TO_PICKUP":
            self._request(car, f"Q{index}")
        elif car.phase == "TO_DROPOFF":
            self._request(car, f"Y{index}")
        elif car.phase in ("LOADING", "UNLOADING"):
            car.reason = car.phase.title()
            car.timer -= self.dt
            if car.timer <= 0:
                if car.phase == "LOADING":
                    car.loaded = True
                    car.phase = "TO_DROPOFF"
                else:
                    car.loaded = False
                    car.completed += 1
                    self.completed += 1
                    job = dict(
                        agv_id=car.id,
                        job_id=self.completed,
                        pickup=f"Q{index}",
                        dropoff=f"Y{index}",
                        started_s=car.job_started,
                        completed_s=self.time,
                        cycle_time_s=self.time - car.job_started,
                    )
                    self.jobs.append(job)
                    self.event("JOB_COMPLETED", car, str(job["cycle_time_s"]))
                    car.phase = "IDLE"
        elif car.phase == "CHARGING":
            car.reason = "Charging at reserved single-slot charger"
            car.battery = min(90.0, car.battery + 0.3 * self.dt)
            if car.battery >= 90.0 - 1e-8:
                car.phase = "IDLE"

    def _move(self, car):
        remaining = car.route.length - car.progress
        distance = self._obstacle_distance(car)
        car.observed_stop = distance
        # Low local-only speed permits stopping within the 2 m near-field horizon.
        limit = (2.0 if car.loaded else 3.0) if self.enabled else 0.8
        # Mapped pedestrian crossing: approach slowly even before a person is detected.
        # This is a road rule, independent of obstacle ground truth or sensing mode.
        if (
            abs(car.x - 60 * self.layout_scale) < 12
            and abs(car.y - 64 * self.layout_scale) < 18
        ):
            limit = min(limit, 0.8)
        # Look ahead for tighter curves before entering them.
        if any(
            abs(car.route.pose(min(car.route.length, car.progress + s))[3]) > 0
            for s in range(10)
        ):
            limit = min(limit, 1.5)
        limit = min(
            limit,
            math.sqrt(max(0, 2 * 0.8 * max(0, remaining - 0.01))),
            math.sqrt(max(0, 2 * 0.8 * max(0, distance - car.speed * 0.25 - 0.6))),
        )
        acceleration = (
            0.5
            if car.speed < limit
            else (-1.5 if distance < braking_distance(car.speed) else -0.8)
        )
        new_speed = (
            max(0.0, min(limit, car.speed + acceleration * self.dt))
            if acceleration > 0
            else max(limit, car.speed + acceleration * self.dt)
        )
        travel = (car.speed + new_speed) * 0.5 * self.dt
        # Numerical arrival at <=1 cm only once nearly stationary.
        if remaining < 0.011 and new_speed < 0.08:
            travel = remaining
            new_speed = max(0, car.speed - 1.5 * self.dt)
        travel = min(remaining, travel)
        old = (car.x, car.y, car.heading)
        car.progress += travel
        car.x, car.y, car.heading, _ = car.route.pose(car.progress)
        car.speed = new_speed
        car.distance += travel
        use = travel * (0.018 if car.loaded else 0.012)
        car.energy += use
        car.battery = max(0, car.battery - use)
        car.reason = (
            "Yielding to pedestrian crossing"
            if distance < 10 and self.obstacles_enabled
            and (
                35 <= self.crossing_phase % 90 < 47
                or 70 <= self.crossing_phase % 90 < 82
            )
            else "Obstacle: braking / waiting"
            if distance < 10
            else "Following reserved route"
        )
        # Substep swept collision evaluation; no rollback or hidden obstacle oracle.
        for i in range(1, 4):
            angle_delta = math.atan2(
                math.sin(car.heading - old[2]), math.cos(car.heading - old[2])
            )
            pose = (
                old[0] + (car.x - old[0]) * i / 3,
                old[1] + (car.y - old[1]) * i / 3,
                old[2] + angle_delta * i / 3,
            )
            body = footprint(car, pose=pose)
            others = [footprint(v) for v in self.vehicles.values() if v.id != car.id]
            solids = [
                rectangle(o["x"], o["y"], o["width"], o["height"])
                for o in self._scene()
            ]
            solids += [
                rectangle(
                    b["x"] + b["width"] / 2,
                    b["y"] + b["height"] / 2,
                    b["width"],
                    b["height"],
                )
                for b in self.map.blocks
            ]
            if any(overlaps(body, p) for p in others + solids):
                self.crashed = True
                self.halt_reason = "COLLISION"
                self.event("COLLISION", car)
                return
        if remaining - travel < 1e-8 and car.speed < 0.001:
            car.node = car.goal
            car.route = None
            self.reservations.pop(car.id, None)
            self.event("ARRIVED", car, car.node)
            if car.phase == "TO_CHARGER":
                car.phase = "CHARGING"
                self.event("CHARGING", car)
            elif car.phase == "TO_DROPOFF":
                car.phase = "UNLOADING"
                car.timer = 15.0
            else:
                car.phase = "IDLE"

    def tick(self, paused=False, enabled=True):
        if paused or self.crashed:
            return
        if self.enabled != enabled:
            for key in self.vehicles:
                self.sensor_queue[key].clear()
                self.observations[key] = []
            self.event("SENSING_MODE", detail="wide" if enabled else "local")
        self.enabled = enabled
        self.steps += 1
        self.time = self.steps * self.dt
        next_phase = self.crossing_phase + self.dt
        phase = self.crossing_phase % 90
        entering = phase < 35 <= phase + self.dt or phase < 70 <= phase + self.dt
        occupied_crossing = any(
            abs(v.x - 60 * self.layout_scale) < 8
            and abs(v.y - 64 * self.layout_scale) < 10
            for v in self.vehicles.values()
        )
        if not (entering and occupied_crossing):
            self.crossing_phase = next_phase
        scene = self._scene()
        # Oldest waiter first; reservations acquired atomically and released on arrival.
        for car in sorted(self.vehicles.values(), key=lambda v: (-v.wait, v.id)):
            self._sense(car, scene, enabled)
            car.battery = max(0, car.battery - 0.001 * self.dt)
            car.energy += 0.001 * self.dt
            if car.battery <= 0:
                self.crashed = True
                self.halt_reason = "BATTERY_DEPLETED"
                self.event("BATTERY_DEPLETED", car)
                return
            if car.route:
                self._move(car)
            else:
                self._station(car)
            if self.crashed:
                return

    def snapshot(self):
        fleet = []
        for car in self.vehicles.values():
            fleet.append(
                dict(
                    id=car.id,
                    pos=[car.x, car.y],
                    heading_rad=car.heading,
                    speed_mps=car.speed,
                    length_m=car.length,
                    width_m=car.width,
                    battery_pct=car.battery,
                    loaded=car.loaded,
                    phase=car.phase,
                    reason=self.halt_reason + ": simulation halted"
                    if self.crashed
                    else car.reason,
                    status="MOVING"
                    if not self.crashed and car.speed > 0.01
                    else "STOPPED",
                    completed=car.completed,
                    distance_m=car.distance,
                    energy_pct=car.energy,
                    wait_s=car.wait,
                    total_wait_s=car.total_wait,
                    path=car.route.samples(car.progress) if car.route else [],
                    goal=car.goal,
                )
            )
        return dict(
            sim_time_s=round(self.time, 3),
            seed=self.seed,
            fleet=fleet,
            map=self.map.snapshot(),
            obstacles=self._scene(),
            observations=self.observations,
            closed_lanes=[">".join(e) for e in sorted(self.closed)],
            completed_jobs=self.completed,
            collision=self.halt_reason == "COLLISION",
            halted=self.crashed,
            halt_reason=self.halt_reason,
            crossing_active=self.obstacles_enabled
            and (
                35 <= self.crossing_phase % 90 < 47
                or 70 <= self.crossing_phase % 90 < 82
            ),
            events=list(self.events)[-20:],
            jobs=list(self.jobs)[-20:],
            config=self.config,
        )
