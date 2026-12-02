"""Runtime contracts for signed radial TTC and measurement freshness."""
from pathlib import Path
import sys
import unittest
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from edge_server.safety_monitor import SafetyMonitor


def ego(r=10., v=3., **fields):
    return {'estimated_range_m': r, 'radial_velocity_mps': v, **fields}


def target(r=14., v=0., **fields):
    return {'track_id': 1, 'range_m': r, 'velocity_mps': v, 'confirmed': True, **fields}


class SignedTTCContracts(unittest.TestCase):
    def test_stationary_obstacle_in_front_uses_ego_speed(self):
        alerts = SafetyMonitor().evaluate({'agv': ego()}, [target()])
        self.assertEqual(alerts[0]['action'], 'EMERGENCY_STOP')
        self.assertAlmostEqual(alerts[0]['ttc_s'], 4/3, places=2)

    def test_receding_target_does_not_trigger_from_absolute_speed(self):
        self.assertEqual(SafetyMonitor().evaluate({'agv': ego(v=1.)}, [target(r=12.2, v=2.5)]), [])

    def test_target_behind_uses_opposite_closing_direction(self):
        monitor = SafetyMonitor()
        self.assertEqual(monitor.evaluate({'agv': ego()}, [target(r=6., v=0.)]), [])
        self.assertTrue(monitor.evaluate({'agv': ego(v=0.)}, [target(r=6., v=3.)]))

    def test_proximity_is_not_assumed_to_be_self_track(self):
        self.assertTrue(SafetyMonitor().evaluate({'agv': ego(v=0.)}, [target(r=10.1)]))
        self.assertEqual(SafetyMonitor().evaluate({'agv': ego(self_track_id=1)}, [target(r=10.1)]), [])

    def test_state_age_and_measurement_age_have_distinct_roles(self):
        monitor = SafetyMonitor()
        # Target's old state is approaching; propagate its own state once.
        self.assertTrue(monitor.evaluate({'agv': ego(v=0.)}, [target(r=14.8, v=-3., age_s=.2)]))
        # A predicted state can be recent while its supporting measurement is stale.
        alerts = monitor.evaluate({'agv': ego()}, [target(age_s=0., measurement_age_s=.4)])
        self.assertEqual(alerts[0]['reason'], 'STALE_TRACK')
        self.assertIsNone(alerts[0]['ttc_s'])

    def test_unknown_ego_motion_or_invalid_values_fail_closed(self):
        monitor = SafetyMonitor()
        for agv in ({'estimated_range_m': 10.}, ego(v=float('nan')), ego(age_s=.5)):
            with self.subTest(agv=agv):
                self.assertTrue(monitor.evaluate({'agv': agv}, [target()]))
        self.assertTrue(monitor.evaluate({'agv': ego()}, [target(r=float('nan'))]))

    def test_unconfirmed_tracks_are_not_hazards_and_disabled_has_no_sensing(self):
        self.assertEqual(SafetyMonitor().evaluate({'agv': ego()}, [target(confirmed=False)]), [])
        self.assertEqual(SafetyMonitor().evaluate({'agv': ego()}, [target()], False), [])
