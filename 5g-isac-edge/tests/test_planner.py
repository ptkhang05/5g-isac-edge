"""Behavioral contract for bounded prioritized planning with held goals."""

from collections import OrderedDict
import random
import unittest
from unittest.mock import patch

from edge_server import fleet_orchestrator as planner_module
from edge_server.fleet_orchestrator import FleetOrchestrator


class PlannerTests(unittest.TestCase):
    def planner(self, width=5, height=3, horizon=12, budget_s=1.0):
        planner = FleetOrchestrator(
            width, height, horizon=horizon, budget_s=budget_s
        )
        planner.static_obstacles = set()
        return planner

    def assert_safe_complete_plan(self, planner, tasks, routes, dynamic=None):
        """Audit returned paths independently, holding every goal to the horizon."""
        self.assertEqual(list(routes), list(tasks), "A fleet result must be complete and ordered")
        blocked = planner.static_obstacles | set(dynamic or ())
        for agent, (start, goal) in tasks.items():
            path = routes[agent]
            self.assertTrue(path, agent)
            self.assertEqual(path[0], start, agent)
            self.assertEqual(path[-1], goal, agent)
            self.assertLessEqual(len(path) - 1, planner.horizon, agent)
            for x, y in path:
                self.assertTrue(0 <= x < planner.width and 0 <= y < planner.height, agent)
                self.assertNotIn((x, y), blocked, agent)
            for before, after in zip(path, path[1:]):
                self.assertLessEqual(
                    abs(before[0] - after[0]) + abs(before[1] - after[1]), 1, agent
                )

        agents = list(tasks)
        for t in range(planner.horizon + 1):
            positions = {
                agent: routes[agent][min(t, len(routes[agent]) - 1)]
                for agent in agents
            }
            self.assertEqual(
                len(set(positions.values())), len(agents),
                f"Vertex collision at t={t}: {positions}",
            )
            if t:
                previous = {
                    agent: routes[agent][min(t - 1, len(routes[agent]) - 1)]
                    for agent in agents
                }
                for i, agent in enumerate(agents):
                    for other in agents[i + 1:]:
                        self.assertFalse(
                            previous[agent] == positions[other]
                            and previous[other] == positions[agent],
                            f"Edge swap at t={t}: {agent}, {other}",
                        )

    def test_plan_path_returns_a_complete_route(self):
        planner = self.planner()
        planner.static_obstacles = {(1, 0)}
        tasks = OrderedDict([("solo", ((0, 0), (4, 0)))])
        path = planner.plan_path(*tasks["solo"])
        self.assert_safe_complete_plan(planner, tasks, {"solo": path})

    def test_plan_path_reports_unreachable_as_empty(self):
        planner = self.planner(3, 1)
        planner.static_obstacles = {(1, 0)}
        self.assertEqual(planner.plan_path((0, 0), (2, 0)), [])

    def test_safe_start_equal_to_goal_returns_singleton(self):
        planner = self.planner()
        self.assertEqual(planner.plan_path((1, 1), (1, 1)), [(1, 1)])

    def test_static_and_dynamic_blocked_endpoints_are_rejected(self):
        for source in ("static", "dynamic"):
            for endpoint in ("start", "goal", "both"):
                with self.subTest(source=source, endpoint=endpoint):
                    planner = self.planner()
                    start, goal = (0, 0), (3, 0)
                    if endpoint == "both":
                        start = goal = (1, 1)
                    blocked = {goal if endpoint == "goal" else start}
                    dynamic = blocked if source == "dynamic" else set()
                    planner.static_obstacles = blocked if source == "static" else set()
                    self.assertEqual(planner.plan_path(start, goal, dynamic), [])
                    self.assertEqual(planner.plan_fleet({"agent": (start, goal)}, dynamic), {})

    def test_out_of_bounds_endpoints_are_rejected(self):
        for outside in ((-1, 0), (0, -1), (5, 0), (0, 3)):
            for start, goal in ((outside, (1, 1)), ((1, 1), outside)):
                with self.subTest(start=start, goal=goal):
                    planner = self.planner()
                    self.assertEqual(planner.plan_path(start, goal), [])
                    self.assertEqual(planner.plan_fleet({"agent": (start, goal)}), {})

    def test_horizon_limits_the_full_route(self):
        too_short = self.planner(4, 1, horizon=2)
        tasks = OrderedDict([("solo", ((0, 0), (3, 0)))])
        self.assertEqual(too_short.plan_path(*tasks["solo"]), [])
        self.assertEqual(too_short.plan_fleet(tasks), {})

        sufficient = self.planner(4, 1, horizon=3)
        routes = sufficient.plan_fleet(tasks)
        self.assert_safe_complete_plan(sufficient, tasks, routes)

    def test_two_agents_can_swap_using_a_side_lane(self):
        planner = self.planner(3, 2)
        tasks = OrderedDict([
            ("first", ((0, 0), (2, 0))),
            ("second", ((2, 0), (0, 0))),
        ])
        routes = planner.plan_fleet(tasks)
        self.assert_safe_complete_plan(planner, tasks, routes)

    def test_two_cell_swap_is_infeasible_and_returns_no_partial_fleet(self):
        planner = self.planner(2, 1)
        tasks = OrderedDict([
            ("first", ((0, 0), (1, 0))),
            ("second", ((1, 0), (0, 0))),
        ])
        self.assertEqual(planner.plan_fleet(tasks), {})

    def test_a_later_failure_discards_already_planned_routes(self):
        planner = self.planner(5, 2)
        planner.static_obstacles = {(4, 1)}
        tasks = OrderedDict([
            ("first", ((0, 0), (1, 0))),
            ("blocked", ((3, 1), (4, 1))),
        ])
        self.assertEqual(planner.plan_fleet(tasks), {})

    def test_duplicate_starts_are_a_time_zero_collision(self):
        planner = self.planner()
        tasks = OrderedDict([
            ("first", ((0, 0), (2, 0))),
            ("second", ((0, 0), (0, 2))),
        ])
        self.assertEqual(planner.plan_fleet(tasks), {})

    def test_duplicate_final_goals_cannot_both_be_held(self):
        planner = self.planner()
        tasks = OrderedDict([
            ("first", ((0, 0), (2, 0))),
            ("second", ((4, 0), (2, 0))),
        ])
        self.assertEqual(planner.plan_fleet(tasks), {})

    def test_arrived_goal_remains_reserved_for_later_routes(self):
        planner = self.planner(4, 2)
        tasks = OrderedDict([
            ("first", ((0, 0), (1, 0))),
            ("second", ((3, 0), (0, 0))),
        ])
        routes = planner.plan_fleet(tasks)
        self.assert_safe_complete_plan(planner, tasks, routes)

    def test_future_visit_to_a_goal_requires_delayed_final_arrival(self):
        planner = self.planner(5, 2)
        tasks = OrderedDict([
            ("first", ((0, 0), (4, 0))),
            ("second", ((2, 1), (2, 0))),
        ])
        routes = planner.plan_fleet(tasks)
        self.assert_safe_complete_plan(planner, tasks, routes)
        future_visit = max(t for t, pos in enumerate(routes["first"]) if pos == (2, 0))
        self.assertGreater(len(routes["second"]) - 1, future_visit)

    def test_start_equal_to_goal_must_leave_and_return_if_future_route_crosses(self):
        planner = self.planner(5, 2)
        tasks = OrderedDict([
            ("first", ((0, 0), (4, 0))),
            ("second", ((2, 0), (2, 0))),
        ])
        routes = planner.plan_fleet(tasks)
        self.assert_safe_complete_plan(planner, tasks, routes)
        self.assertGreater(len(routes["second"]), 1)
        self.assertTrue(any(pos != (2, 0) for pos in routes["second"]))

    def test_nonpositive_horizon_is_rejected(self):
        for horizon in (0, -1):
            with self.subTest(horizon=horizon), self.assertRaises(ValueError):
                FleetOrchestrator(horizon=horizon)

    def test_budget_must_be_finite_and_positive(self):
        for budget in (0.0, -0.1, float("inf"), -float("inf"), float("nan")):
            with self.subTest(budget=budget), self.assertRaises(ValueError):
                FleetOrchestrator(budget_s=budget)

    def test_timeout_returns_failure_for_path_and_fleet(self):
        planner = self.planner()
        tasks = OrderedDict([("solo", ((0, 0), (4, 0)))])
        for fleet in (False, True):
            with self.subTest(fleet=fleet):
                # Expire on the first deadline check, without wall-clock assertions.
                clock = iter((0.0, 2.0))
                with patch.object(
                    planner_module.time, "perf_counter",
                    side_effect=lambda: next(clock, 2.0),
                ):
                    result = planner.plan_fleet(tasks) if fleet else planner.plan_path(*tasks["solo"])
                self.assertEqual(result, {} if fleet else [])

    def test_seeded_twelve_agent_yard_results_are_complete_and_collision_free(self):
        successes = 0
        for seed in range(30):
            with self.subTest(seed=seed):
                planner = FleetOrchestrator(20, 12, horizon=60, budget_s=1.0)
                dynamic = {(7, 5), (7, 6), (12, 5), (12, 6)} if seed % 2 else set()
                blocked = planner.static_obstacles | dynamic
                free = [(x, y) for x in range(20) for y in range(12) if (x, y) not in blocked]
                selected = random.Random(300 + seed).sample(free, 24)
                tasks = OrderedDict(
                    (f"agv-{i}", (selected[i], selected[i + 12])) for i in range(12)
                )
                routes = planner.plan_fleet(tasks, dynamic)
                if routes:
                    successes += 1
                    self.assert_safe_complete_plan(planner, tasks, routes, dynamic)
                else:
                    self.assertEqual(routes, {})
        self.assertGreater(successes, 0, "The seeded yard cases must exercise successful plans")


if __name__ == "__main__":
    unittest.main()
