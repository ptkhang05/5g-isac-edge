"""Exercise the same frame handler/watchdog used by the live ZMQ consumer."""
from pathlib import Path
import sys
import time
import unittest
from unittest.mock import AsyncMock, Mock, patch
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import edge_server.app as server


class FrameFlowContracts(unittest.IsolatedAsyncioTestCase):
    async def test_off_frame_moves_and_watchdog_does_not_stop_fresh_scene(self):
        self.edge.agv_step_interval = 1
        await server.toggle_isac(False)
        before = {i: list(a['pos']) for i, a in self.edge.gateway.fleet.items()}
        frame = self.frame()
        frame['simulation_obstacles'] = []
        await server.process_isac_frame(frame, 0)
        await server.check_sensor_timeout()
        self.assertTrue(any(a['pos'] != before[i] for i, a in self.edge.gateway.fleet.items()))
        self.assertTrue(all(a['status']=='MOVING' for a in self.edge.gateway.fleet.values()))
        self.assertEqual(self.edge.latest_snapshot['tracks'], [])
        self.assertEqual(self.edge.latest_snapshot['dynamic_obstacles'], [])

    async def test_off_local_obstacle_stops_only_the_vehicle_in_front_of_it(self):
        await server.toggle_isac(False)
        frame = self.frame()
        frame['simulation_obstacles'] = [[2, 5]]
        await server.process_isac_frame(frame, 0)
        self.assertEqual(self.edge.gateway.fleet['AGV-01']['stop_reason'], 'LOCAL_OBSTACLE')
        self.assertEqual(self.edge.gateway.fleet['AGV-02']['status'], 'MOVING')

    async def test_off_does_not_use_radio_predictions_and_on_starts_with_new_tracks(self):
        self.edge.tracker.step([dict(range_m=10., velocity_mps=1., snr_db=20.)])
        await server.toggle_isac(False)
        self.assertEqual(self.edge.tracker.tracks, {})
        frame = self.frame(detections=[dict(range_m=1., velocity_mps=1., snr_db=20.)])
        frame['simulation_obstacles'] = []
        await server.process_isac_frame(frame, 0)
        self.assertEqual(self.edge.latest_snapshot['tracks'], [])
        await server.toggle_isac(True)
        await server.process_isac_frame(self.frame(), 1)
        self.assertEqual(self.edge.latest_snapshot['tracks'], [])

    async def test_off_missing_scene_and_expired_source_still_stop(self):
        await server.toggle_isac(False)
        await server.process_isac_frame(self.frame(), 0)
        self.assertTrue(all(a['status']=='EMERGENCY_STOP' for a in self.edge.gateway.fleet.values()))
        frame = self.frame()
        frame['simulation_obstacles'] = []
        await server.process_isac_frame(frame, 0)
        self.edge.last_frame_monotonic = time.monotonic()-2
        await server.check_sensor_timeout()
        self.assertTrue(all(a['stop_reason']=='SENSOR_TIMEOUT' for a in self.edge.gateway.fleet.values()))

    async def test_off_rejects_malformed_scene_and_hardware_mode_cannot_supply_simulation_scene(self):
        await server.toggle_isac(False)
        for scene in (None, [[-1, 5]], [[1.5, 5]], [[True, 5]], [[1]], 'clear'):
            with self.subTest(scene=scene):
                frame = self.frame()
                frame['simulation_obstacles'] = scene
                await server.process_isac_frame(frame, 0)
                self.assertTrue(all(a['stop_reason']=='INVALID_SENSOR_FRAME' for a in self.edge.gateway.fleet.values()))
        frame = self.frame()
        frame.update(mode='usrp', simulation_obstacles=[])
        await server.process_isac_frame(frame, 0)
        self.assertTrue(all(a['stop_reason']=='WAITING_FOR_LOCAL_SENSOR' for a in self.edge.gateway.fleet.values()))

    async def asyncSetUp(self):
        self.edge = server.EdgeState()
        self.state_patch = patch.object(server, 'state', self.edge)
        self.state_patch.start()
        self.log_patch = patch.object(server, 'log_safety_event')
        self.log_patch.start()
        self.track_log_patch = patch.object(server, 'log_track_observations')
        self.track_log_patch.start()
        self.edge.gateway.send_command = AsyncMock()

    async def asyncTearDown(self):
        self.state_patch.stop()
        self.log_patch.stop()
        self.track_log_patch.stop()

    def frame(self, stamp=None, detections=None):
        return dict(timestamp=time.time() if stamp is None else stamp, frame_id=1, mode='simulation',
                    detections=[] if detections is None else detections, rd_heatmap_db=[])

    async def test_frame_uses_timestamp_delta_in_existing_tracker(self):
        self.edge.tracker.step = Mock(return_value=[])
        stamp = time.time()
        self.edge.last_source_stamp = stamp-.25
        await server.process_isac_frame(self.frame(stamp), 1)
        self.assertAlmostEqual(self.edge.tracker.step.call_args.kwargs['dt'], .25)

    async def test_stale_or_invalid_frames_stop_before_moving(self):
        for frame in (self.frame(time.time()-2), self.frame(detections=[dict(range_m=float('nan'), velocity_mps=1)])):
            await server.process_isac_frame(frame, 0)
            self.assertTrue(all(a['status']=='EMERGENCY_STOP' for a in self.edge.gateway.fleet.values()))

    async def test_warning_reaches_command_and_snapshot_without_overwrite(self):
        a = self.edge.gateway.fleet['AGV-01']
        tracks = [dict(track_id=1, range_m=a['estimated_range_m']+.1, velocity_mps=0., confirmed=True)]
        self.edge.tracker.step = Mock(return_value=tracks)
        self.edge.tracker.tracks = {}
        before = list(a['pos'])
        await server.process_isac_frame(self.frame(), 0)
        self.assertEqual(a['status'], 'EMERGENCY_STOP')
        self.assertEqual(a['pos'], before)
        command = next(c.args[1] for c in self.edge.gateway.send_command.await_args_list if c.args[0]=='AGV-01')
        self.assertEqual(command['cmd'], 'EMERGENCY_STOP')
        self.assertTrue(self.edge.latest_snapshot['alerts'])

    async def test_watchdog_pause_and_toggle_publish_stop(self):
        self.edge.last_frame_monotonic = time.monotonic()-2
        await server.check_sensor_timeout()
        self.assertTrue(all(a['status']=='EMERGENCY_STOP' for a in self.edge.gateway.fleet.values()))
        await server.toggle_pause(True)
        self.assertTrue(self.edge.latest_snapshot['paused'])
        await server.toggle_isac(False)
        self.assertFalse(self.edge.latest_snapshot['isac_enabled'])

    async def test_supporting_measurement_age_accumulates_irregular_missed_frames(self):
        for stamp in (100., 100.05, 100.1):
            with patch.object(server.time, 'time', return_value=stamp):
                await server.process_isac_frame(self.frame(stamp, [dict(range_m=10., velocity_mps=0., snr_db=20.)]), 1)
        ages = []
        for stamp in (100.39, 100.4):
            with patch.object(server.time, 'time', return_value=stamp):
                await server.process_isac_frame(self.frame(stamp), 1)
            ages.append(self.edge.latest_snapshot['tracks'][0]['measurement_age_s'])
        self.assertAlmostEqual(ages[0], .29)
        self.assertAlmostEqual(ages[1], .30)
