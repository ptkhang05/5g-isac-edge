"""Deterministic contracts for the independent research benchmark suite."""
import math
from pathlib import Path
import sys
import unittest

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import metrics
import phy
import planning


class DetectionContracts(unittest.TestCase):
    def test_permuted_exact_detections_match_one_to_one(self):
        result = metrics.match_detections(np.array([[10., 1.], [20., -1.]]),
                                          np.array([[20., -1.], [10., 1.]]))
        self.assertEqual((result["tp"], result["fp"], result["fn"]), (2, 0, 0))
        self.assertEqual(set(map(tuple, result["pairs"])), {(0, 1), (1, 0)})
        for key in ("range_rmse_m", "velocity_rmse_mps", "gospa_scaled"):
            self.assertAlmostEqual(result[key], 0.)

    def test_one_estimate_cannot_explain_two_truths(self):
        result = metrics.match_detections(np.array([[0., 0.], [1., 0.]]), np.array([[0., 0.]]))
        self.assertEqual((result["tp"], result["fp"], result["fn"]), (1, 0, 1))
        self.assertEqual(len(result["pairs"]), 1)
        self.assertAlmostEqual(result["gospa_scaled"], math.sqrt(.5))

    def test_optimal_assignment_uses_normalized_joint_error(self):
        result = metrics.match_detections(np.array([[0., 0.], [1.2, 0.]]),
                                          np.array([[.3, 0.], [0., .6]]), scales=(3., 1.))
        self.assertEqual(set(map(tuple, result["pairs"])), {(0, 1), (1, 0)})
        self.assertAlmostEqual(result["range_rmse_m"], math.sqrt(.81 / 2))
        self.assertAlmostEqual(result["velocity_rmse_mps"], math.sqrt(.36 / 2))
        self.assertAlmostEqual(result["gospa_scaled"], math.sqrt(.45))

    def test_out_of_gate_detection_reports_both_penalties(self):
        result = metrics.match_detections(np.array([[0., 0.]]), np.array([[30., 0.]]))
        self.assertEqual((result["tp"], result["fp"], result["fn"]), (0, 1, 1))
        self.assertEqual(result["pairs"], [])
        self.assertAlmostEqual(result["gospa_scaled"], 1.)
        self.assertIsNone(result["range_rmse_m"])
        self.assertIsNone(result["velocity_rmse_mps"])

    def test_empty_inputs_keep_cardinality_penalties_and_undefined_rmse(self):
        empty, point = np.empty((0, 2)), np.array([[0., 0.]])
        for truth, estimates, counts, score in ((empty, empty, (0, 0, 0), 0.),
                (point, empty, (0, 0, 1), math.sqrt(.5)),
                (empty, point, (0, 1, 0), math.sqrt(.5))):
            with self.subTest(counts=counts):
                result = metrics.match_detections(truth, estimates)
                self.assertEqual(tuple(result[k] for k in ("tp", "fp", "fn")), counts)
                self.assertAlmostEqual(result["gospa_scaled"], score)
                self.assertIsNone(result["range_rmse_m"])
                self.assertIsNone(result["velocity_rmse_mps"])


class PhyContracts(unittest.TestCase):
    def test_os_threshold_satisfies_exponential_order_statistic_pfa(self):
        for n, k, pfa in ((32, 24, 1e-4), (8, 1, .01), (8, 8, .001)):
            with self.subTest(n=n, k=k):
                alpha = phy.os_threshold(n, k, pfa)
                self.assertGreater(alpha, 0.)
                actual = math.prod((n - i) / (n - i + alpha) for i in range(k))
                self.assertAlmostEqual(actual, pfa, delta=pfa * 1e-7)

    def test_doppler_bins_are_fft_centers_for_even_and_odd_lengths(self):
        for m, expected in ((4, [-.5, -.25, 0., .25]), (5, [-.4, -.2, 0., .2, .4])):
            with self.subTest(m=m):
                axis = phy.doppler_axis(m, .1, .2)
                np.testing.assert_allclose(axis, expected, atol=1e-12)
                self.assertEqual(axis[m // 2], 0.)


class PlanningContracts(unittest.TestCase):
    def test_audit_reports_success_and_path_costs(self):
        tasks = [((0, 0), (2, 0)), ((0, 1), (1, 1))]
        result = planning.audit_paths([[(0, 0), (1, 0), (2, 0)], [(0, 1), (1, 1)]], tasks, set(), 3, 2)
        self.assertTrue(result["success"])
        self.assertEqual((result["collisions"], result["makespan"], result["sum_cost"]), (0, 2, 3))

    def test_audit_holds_final_goals_when_counting_vertex_collisions(self):
        tasks = [((0, 0), (1, 0)), ((2, 0), (0, 0))]
        paths = [[(0, 0), (1, 0)], [(2, 0), (2, 1), (1, 1), (1, 0), (0, 0)]]
        result = planning.audit_paths(paths, tasks, set(), 3, 2)
        self.assertEqual(result["collisions"], 1)
        self.assertFalse(result["success"])

    def test_audit_counts_edge_swaps(self):
        tasks = [((0, 0), (1, 0)), ((1, 0), (0, 0))]
        result = planning.audit_paths([[(0, 0), (1, 0)], [(1, 0), (0, 0)]], tasks, set(), 2, 1)
        self.assertEqual(result["collisions"], 1)
        self.assertFalse(result["success"])

    def test_audit_rejects_truncated_wrong_endpoint_blocked_and_invalid_paths(self):
        for path, blocked in (([(0, 0), (1, 0)], set()), ([(1, 0), (2, 0)], set()),
                ([(0, 0), (1, 0), (2, 0)], {(1, 0)}), ([(0, 0), (2, 0)], set()),
                ([(0, 0), (0, -1), (1, -1), (2, -1), (2, 0)], set())):
            with self.subTest(path=path, blocked=blocked):
                self.assertFalse(planning.audit_paths([path], [((0, 0), (2, 0))], blocked, 3, 2)["success"])

    def test_both_planners_solve_swap_with_detour(self):
        tasks = [((0, 0), (2, 0)), ((2, 0), (0, 0))]
        for planner in (planning.prioritized, planning.cbs):
            with self.subTest(planner=planner.__name__):
                result = planner(tasks, set(), 3, 2, horizon=20)
                self.assertEqual(result["status"], "ok")
                self.assertEqual(len(result["paths"]), len(tasks))
                self.assertTrue(planning.audit_paths(result["paths"], tasks, set(), 3, 2)["success"])

    def test_impossible_swap_and_short_horizon_never_report_success(self):
        cases = [([((0, 0), (1, 0)), ((1, 0), (0, 0))], 2, 8),
                 ([((0, 0), (4, 0))], 5, 2)]
        for tasks, width, horizon in cases:
            for planner in (planning.prioritized, planning.cbs):
                with self.subTest(planner=planner.__name__, tasks=tasks):
                    result = planner(tasks, set(), width, 1, horizon=horizon)
                    self.assertIn(result["status"], ("infeasible", "timeout"))
                    self.assertFalse(result.get("paths"))


if __name__ == "__main__":
    unittest.main()
