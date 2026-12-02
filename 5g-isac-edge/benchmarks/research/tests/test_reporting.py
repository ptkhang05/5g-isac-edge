"""Reporting must preserve failures, missing measurements and matched inputs."""
from pathlib import Path
import sys
import unittest
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from reporting import summarize, paired_deltas, validate_matched_rows


def row(method, seed, value, digest='same'):
    return dict(suite='test', scenario='case', profile='p', method=method,
                seed=seed, dataset_hash=digest, status='ok', error=value)


class ReportingContracts(unittest.TestCase):
    def test_missing_rmse_is_not_scored_as_zero(self):
        summary = summarize([row('runtime_current', 0, None), row('runtime_current', 1, 2.)])
        metric = next(r for r in summary if r['metric'] == 'error')
        self.assertEqual(metric['n'], 1)
        self.assertEqual(metric['mean'], 2)
        self.assertIsNone(metric['ci95_low'])

    def test_paired_deltas_use_matching_seeds(self):
        rows = [row('runtime_current', 0, 10), row('new', 0, 8),
                row('runtime_current', 1, 20), row('new', 1, 18)]
        result = next(r for r in paired_deltas(rows) if r['metric'] == 'error')
        self.assertEqual(result['n'], 2)
        self.assertEqual(result['mean'], -2)

    def test_mismatched_input_and_duplicate_method_raise(self):
        for rows in ([row('old', 0, 1), row('new', 0, 1, 'different')],
                     [row('old', 0, 1), row('old', 0, 1)]):
            with self.assertRaises(ValueError):
                validate_matched_rows(rows)

    def test_rate_intervals_stay_inside_probability_bounds(self):
        rows = [dict(row('new', seed, None), success=0) for seed in range(5)]
        rate = next(r for r in summarize(rows) if r['metric'] == 'success')
        self.assertGreater(rate['ci95_high'], 0)
        self.assertGreaterEqual(rate['ci95_low'], 0)
        self.assertLessEqual(rate['ci95_high'], 1)
