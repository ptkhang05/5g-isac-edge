"""Deterministic tracking and stop-policy contracts for research only."""
from copy import deepcopy
import math
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import tracking
import safety


class TrackingContracts(unittest.TestCase):
    def test_constant_velocity_track_confirms_and_remains_finite(self):
        for imm in (False, True):
            with self.subTest(imm=imm):
                tracker, identities, first_confirmed = tracking.ResearchTracker(imm=imm), [], None
                for frame in range(8):
                    distance = 10. + frame * .1
                    tracks = tracker.step([{"range_m": distance, "velocity_mps": 1., "snr_db": 20.}], dt=.1)
                    self.assertTrue(tracks)
                    for track in tracks:
                        self.assertTrue(math.isfinite(track["range_m"]))
                        self.assertTrue(math.isfinite(track["velocity_mps"]))
                    track = min(tracks, key=lambda item: abs(item["range_m"] - distance))
                    identities.append(track["track_id"])
                    self.assertAlmostEqual(track["range_m"], distance, delta=.5)
                    self.assertAlmostEqual(track["velocity_mps"], 1., delta=.5)
                    if track["confirmed"] and first_confirmed is None:
                        first_confirmed = frame + 1
                self.assertIsNotNone(first_confirmed)
                self.assertLessEqual(first_confirmed, 5)
                self.assertEqual(len(set(identities)), 1)

    def test_detections_are_not_mutated_and_missing_tracks_expire(self):
        for imm in (False, True):
            tracker = tracking.ResearchTracker(imm=imm)
            detections = [{"range_m": 10., "velocity_mps": 1., "snr_db": 20.}]
            original = deepcopy(detections)
            for _ in range(5):
                tracker.step(detections, dt=.1)
            self.assertEqual(detections, original)
            for _ in range(10):
                tracks = tracker.step([], dt=.1)
            self.assertEqual(tracks, [])

    def test_dataset_is_reproducible_seeded_and_independent(self):
        data = tracking.make_dataset(seed=17, scenario="maneuver", frames=12)
        repeated = tracking.make_dataset(seed=17, scenario="maneuver", frames=12)
        self.assertEqual(data, repeated)
        self.assertNotEqual(data, tracking.make_dataset(seed=18, scenario="maneuver", frames=12))
        self.assertEqual(len(data), 12)
        for frame in data:
            self.assertTrue({"dt", "truth", "detections"}.issubset(frame))
            self.assertGreater(frame["dt"], 0.)
            self.assertTrue(all(len(item) == 3 for item in frame["truth"]))
            for detection in frame["detections"]:
                self.assertTrue({"range_m", "velocity_mps", "snr_db"}.issubset(detection))
        data[0]["detections"].append({"range_m": -999., "velocity_mps": 0., "snr_db": 0.})
        self.assertEqual(repeated, tracking.make_dataset(seed=17, scenario="maneuver", frames=12))


class SafetyContracts(unittest.TestCase):
    def test_braking_distance_includes_latency_kinetics_and_margin(self):
        self.assertAlmostEqual(safety.braking_distance(4., .2, 2., margin=.3), 5.1)
        self.assertEqual(safety.braking_distance(0., .2, 2.), 0.)

    def test_braking_distance_rejects_invalid_physical_parameters(self):
        for speed, delay, decel in ((-1., .2, 2.), (1., -.1, 2.), (1., .2, 0.), (1., .2, -1.)):
            with self.subTest(speed=speed, delay=delay, decel=decel):
                with self.assertRaises(ValueError):
                    safety.braking_distance(speed, delay, decel)

    def test_stop_policies_respect_direction_and_fail_closed_for_stale_or_missing(self):
        for policy in ("signed_ttc", "braking_margin"):
            with self.subTest(policy=policy):
                self.assertFalse(safety.should_stop(policy, gap=10., closing=-1., ego_speed=2., age=.1))
                self.assertTrue(safety.should_stop(policy, gap=1., closing=2., ego_speed=2., age=.1))
                self.assertTrue(safety.should_stop(policy, gap=10., closing=-1., ego_speed=2., age=.31))
                self.assertTrue(safety.should_stop(policy, gap=None, closing=-1., ego_speed=2., age=.1))


if __name__ == "__main__":
    unittest.main()
