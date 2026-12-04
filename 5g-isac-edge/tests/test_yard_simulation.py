"""Deterministic software world; never connects to a physical vehicle."""

import math
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from edge_server.yard_map import YardMap, Route
from edge_server.yard_simulation import YardSimulation
from edge_server.yard_geometry import overlaps, footprint


class YardContracts(unittest.TestCase):
    def test_lane_route_is_directed_and_turns_have_bounded_curvature(self):
        yard = YardMap()
        nodes = yard.plan("Q1", "Y1")
        self.assertGreater(len(nodes), 2)
        for a, b in zip(nodes, nodes[1:]):
            self.assertIn(b, yard.edges[a])
        route = Route([yard.nodes[n] for n in nodes])
        for i in range(int(route.length * 2)):
            x, y, heading, curvature = route.pose(i / 2)
            self.assertLessEqual(abs(curvature), 1 / 8 + 1e-9)
            self.assertTrue(yard.drivable(x, y))

    def test_closure_requires_alternate_directed_path(self):
        yard = YardMap()
        before = yard.plan("Q1", "Y1")
        edge = (before[1], before[2])
        after = yard.plan("Q1", "Y1", closed={edge})
        self.assertTrue(after)
        self.assertNotIn(edge, list(zip(after, after[1:])))

    def test_fixed_step_limits_motion_and_pause_is_exact(self):
        sim = YardSimulation(seed=7)
        for _ in range(1500):
            old = {i: (v.x, v.y, v.speed, v.heading) for i, v in sim.vehicles.items()}
            sim.tick()
            for i, v in sim.vehicles.items():
                x, y, speed, heading = old[i]
                self.assertLessEqual(math.hypot(v.x - x, v.y - y), 3 * 0.05 + 1e-6)
                if not sim.crashed:
                    self.assertLessEqual(v.speed - speed, 0.5 * 0.05 + 1e-6)
                    self.assertGreaterEqual(v.speed - speed, -1.5 * 0.05 - 1e-6)
                self.assertTrue(0 <= v.battery <= 100)
        before = sim.snapshot()
        sim.tick(paused=True)
        self.assertEqual(before, sim.snapshot())

    def test_replay_is_deterministic_and_fleet_has_no_overlap(self):
        first, second = YardSimulation(seed=3), YardSimulation(seed=3)
        for _ in range(5000):
            first.tick()
            second.tick()
            cars = list(first.vehicles.values())
            self.assertFalse(overlaps(footprint(cars[0]), footprint(cars[1])))
        self.assertEqual(first.snapshot(), second.snapshot())
        self.assertFalse(first.crashed)

    def test_long_rollout_completes_jobs_and_charges_without_starvation(self):
        sim = YardSimulation(seed=4, obstacles=False)
        for _ in range(24000):
            sim.tick()
        self.assertFalse(sim.crashed)
        self.assertGreaterEqual(sim.completed, 2)
        self.assertTrue(all(v.completed > 0 for v in sim.vehicles.values()))
        self.assertTrue(any(e["kind"] == "CHARGING" for e in sim.events))

    def test_off_has_only_near_field_observations(self):
        sim = YardSimulation(seed=2)
        car = sim.vehicles["AGV-01"]
        sim.set_obstacle("test", car.x + 15, car.y)
        sim.tick(enabled=False)
        self.assertFalse(any(o["id"] == "test" for o in sim.observations[car.id]))
        for _ in range(10):
            sim.tick(enabled=True)
        self.assertTrue(any(o["id"] == "test" for o in sim.observations[car.id]))

    def test_vehicle_footprint_respects_rotation(self):
        sim = YardSimulation()
        car = sim.vehicles["AGV-01"]
        polygon = footprint(car)
        self.assertAlmostEqual(
            max(p[0] for p in polygon) - min(p[0] for p in polygon), 7
        )
        car.heading = math.pi / 2
        polygon = footprint(car)
        self.assertAlmostEqual(
            max(p[0] for p in polygon) - min(p[0] for p in polygon), 2.5
        )

    def test_observed_obstacle_brakes_then_resumes_when_clear(self):
        sim = YardSimulation(seed=2, obstacles=False)
        sim.set_obstacle("barrier", 50, 8)
        for _ in range(500):
            sim.tick()
        car = sim.vehicles["AGV-01"]
        self.assertFalse(sim.crashed)
        self.assertLess(car.speed, 0.01)
        self.assertGreater(math.dist((car.x, car.y), (50, 8)), car.length / 2)
        before = car.distance
        sim.obstacles.clear()
        for _ in range(500):
            sim.tick()
        self.assertFalse(sim.crashed)
        self.assertGreater(car.distance, before + 5)

    def test_unavoidable_collision_is_recorded_without_rollback(self):
        sim = YardSimulation(obstacles=False)
        car = sim.vehicles["AGV-01"]
        sim.set_obstacle("overlap", car.x, car.y)
        sim.tick()
        sim.tick()
        self.assertTrue(sim.crashed)
        self.assertTrue(sim.snapshot()["collision"])
        self.assertTrue(any(e["kind"] == "COLLISION" for e in sim.events))

    def test_closed_exit_reports_no_path_instead_of_teleporting(self):
        sim = YardSimulation(obstacles=False)
        sim.set_closure(("Q1", "N60_8"), True)
        for _ in range(100):
            sim.tick()
        car = sim.vehicles["AGV-01"]
        self.assertEqual((car.x, car.y), sim.map.nodes["Q1"])
        self.assertTrue(car.reason.startswith("NO_PATH"))
        sim.set_closure(("Q1", "N60_8"), False)
        for _ in range(300):
            sim.tick()
        self.assertGreater(car.distance, 0)

    def test_pedestrian_motion_is_continuous_without_spawning_on_lane(self):
        sim = YardSimulation()
        previous = None
        for step in range(2000):
            sim.crossing_phase = step * sim.dt
            obstacle = sim._scene()[0]
            if previous:
                self.assertLessEqual(
                    math.dist(previous, (obstacle["x"], obstacle["y"])), 0.07
                )
            previous = obstacle["x"], obstacle["y"]

    def test_crossing_pedestrian_seed_three_long_run_regression(self):
        sim = YardSimulation(seed=3)
        for _ in range(24000):
            sim.tick()
        self.assertFalse(sim.crashed)
        self.assertEqual(sim.time, 1200)
        self.assertTrue(all(v.completed > 0 for v in sim.vehicles.values()))

    def test_disjoint_routes_move_concurrently(self):
        sim = YardSimulation(obstacles=False)
        concurrent = 0
        for _ in range(4000):
            sim.tick()
            concurrent += all(v.speed > 0.1 for v in sim.vehicles.values())
        self.assertGreater(concurrent, 100)
        self.assertFalse(sim.crashed)

    def test_default_seed_crossing_and_fleet_complete_twenty_minutes(self):
        sim = YardSimulation(seed=42)
        for _ in range(24000):
            sim.tick()
        self.assertFalse(sim.crashed)
        self.assertEqual(sim.time, 1200)
        self.assertTrue(all(v.completed > 0 for v in sim.vehicles.values()))

    def test_compact_yard_keeps_vehicle_size_and_completes_jobs(self):
        sim = YardSimulation(seed=42, layout_scale=0.75)
        self.assertEqual((sim.map.width, sim.map.height), (120, 75))
        self.assertEqual(sim.vehicles["AGV-01"].length, 7)
        concurrent = 0
        for _ in range(24000):
            sim.tick()
            concurrent += all(v.speed > 0.1 for v in sim.vehicles.values())
        self.assertFalse(sim.crashed)
        self.assertGreater(concurrent, 100)
        self.assertTrue(all(v.completed > 0 for v in sim.vehicles.values()))

    def test_pedestrian_waits_at_curb_until_crossing_is_clear(self):
        sim = YardSimulation()
        car = sim.vehicles["AGV-01"]
        car.x, car.y = 60, 64
        car.phase = "CHARGING"
        sim.crossing_phase = 34.99
        sim.tick()
        self.assertEqual(sim.crossing_phase, 34.99)
        car.x, car.y = 40, 8
        sim.tick()
        self.assertGreater(sim.crossing_phase, 35)
        self.assertTrue(sim.snapshot()["crossing_active"])
