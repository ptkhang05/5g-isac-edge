"""Invalid planner budgets must not create an unbounded search or output."""
from pathlib import Path
import os
import subprocess
import sys
import unittest


class CliContracts(unittest.TestCase):
    def test_rejects_non_finite_or_non_positive_budget_before_execution(self):
        script = Path(__file__).resolve().parents[1]/'run_research.py'
        for budget in ('nan', 'inf', '-inf', '0', '-1'):
            with self.subTest(budget=budget):
                result = subprocess.run([sys.executable, '-B', str(script), '--smoke',
                    '--planner-budget-s='+budget], capture_output=True, text=True, timeout=10)
                self.assertEqual(result.returncode, 2)
                self.assertNotIn('Running ', result.stdout)
                self.assertIn('finite positive', result.stderr)

    def test_help_does_not_import_unselected_application_modules(self):
        script = Path(__file__).resolve().parents[1]/'run_research.py'
        env = dict(os.environ, TX_GAIN_DB='auto')
        result = subprocess.run([sys.executable, '-B', str(script), '--suite', 'safety', '--help'],
                                capture_output=True, text=True, env=env, timeout=10)
        self.assertEqual(result.returncode, 0)
        self.assertIn('usage:', result.stdout)
