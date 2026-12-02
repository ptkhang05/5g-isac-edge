"""Control must honor hazards and fixed stopped vehicles before moving a fleet."""
import asyncio
from pathlib import Path
import sys
import time
import unittest
from unittest.mock import AsyncMock
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from edge_server.agv_gateway import AGVGateway
from edge_server.fleet_orchestrator import FleetOrchestrator
from edge_server.safety_monitor import SafetyMonitor
from edge_server.control import FleetController


class ControlContracts(unittest.IsolatedAsyncioTestCase):
    async def test_isac_off_moves_without_using_radio_tracks_or_remote_obstacles(self):
        gateway, control = self.setup_control()
        track = dict(track_id=1, range_m=10.1, velocity_mps=0., confirmed=True)
        await control.update([track], {(1, 0)}, enabled=False, advance=True,
                             local_obstacles=set())
        self.assertEqual(gateway.fleet['a']['pos'], [1, 0])
        self.assertEqual(gateway.fleet['a']['status'], 'MOVING')

    async def test_isac_off_local_sensor_stops_ahead_and_resumes_when_clear(self):
        gateway, control = self.setup_control()
        alerts = await control.update([], set(), enabled=False, advance=True,
                                      local_obstacles={(1, 0)})
        self.assertEqual(gateway.fleet['a']['pos'], [0, 0])
        self.assertEqual(gateway.fleet['a']['stop_reason'], 'LOCAL_OBSTACLE')
        self.assertEqual(alerts[0]['reason'], 'LOCAL_OBSTACLE')
        await control.update([], set(), enabled=False, advance=True, local_obstacles=set())
        self.assertEqual(gateway.fleet['a']['pos'], [1, 0])

    async def test_isac_off_does_not_anticipate_distant_or_rear_obstacles(self):
        gateway, control = self.setup_control()
        gateway.fleet['a']['pos'] = [1, 0]
        await control.update([], set(), enabled=False, advance=True,
                             local_obstacles={(0, 0), (4, 0)})
        self.assertEqual(gateway.fleet['a']['pos'], [2, 0])
        self.assertEqual(gateway.fleet['a']['status'], 'MOVING')

    async def test_isac_off_hardware_still_requires_localization(self):
        gateway, control = self.setup_control()
        gateway.fleet['a']['mode'] = 'HARDWARE_ESP32'
        gateway.connections['a'] = object()
        await control.update([], set(), enabled=False)
        self.assertEqual(gateway.fleet['a']['stop_reason'], 'WAITING_FOR_LOCALIZATION')
        gateway.update_telemetry('a', dict(pos=[0,0], estimated_range_m=10.,
            radial_velocity_mps=0., timestamp=time.time()))
        await control.update([], set(), enabled=False)
        self.assertEqual(gateway.fleet['a']['status'], 'MOVING')
        self.assertEqual(gateway.fleet['a']['pos'], [0, 0])

    def setup_control(self, width=6, height=2):
        gateway = AGVGateway()
        gateway.fleet = {'a': dict(id='a', pos=[0, 0], goal=[5, 0], path=[], status='MOVING',
                                 mode='SIMULATED', speed_mps=1., estimated_range_m=10., radial_velocity_mps=3.)}
        gateway.send_command = AsyncMock()
        planner = FleetOrchestrator(width, height)
        planner.static_obstacles = set()
        return gateway, FleetController(gateway, planner, SafetyMonitor())

    async def test_hazard_stops_simulation_and_sends_stop_command(self):
        gateway, control = self.setup_control()
        # Choose a close confirmed target: no self inference by proximity.
        track = dict(track_id=1, range_m=10.2, velocity_mps=0., confirmed=True)
        await control.update([track], set(), advance=True, step_dt=1.)
        self.assertEqual(gateway.fleet['a']['pos'], [0, 0])
        self.assertEqual(gateway.fleet['a']['status'], 'EMERGENCY_STOP')
        self.assertEqual(gateway.send_command.await_args.args[1]['cmd'], 'EMERGENCY_STOP')

    async def test_failed_fleet_plan_cannot_move_any_agent(self):
        gateway, control = self.setup_control(width=2, height=1)
        gateway.fleet['a'].update(pos=[0, 0], goal=[1, 0])
        gateway.fleet['b'] = dict(gateway.fleet['a'], id='b', pos=[1, 0], goal=[0, 0])
        before = {k: list(v['pos']) for k, v in gateway.fleet.items()}
        await control.update([], set(), advance=True, step_dt=1.)
        self.assertEqual(before, {k: v['pos'] for k, v in gateway.fleet.items()})
        self.assertTrue(all(v['status']=='EMERGENCY_STOP' for v in gateway.fleet.values()))

    async def test_stopped_agent_cell_is_blocked_for_every_other_route(self):
        gateway, control = self.setup_control()
        gateway.fleet['b'] = dict(gateway.fleet['a'], id='b', pos=[2, 0], goal=[2, 1], estimated_range_m=30.)
        track = dict(track_id=3, range_m=30.1, velocity_mps=0., confirmed=True)
        await control.update([track], set(), step_dt=1.)
        self.assertEqual(gateway.fleet['b']['status'], 'EMERGENCY_STOP')
        self.assertNotIn((2, 0), list(map(tuple, gateway.fleet['a']['path'])))

    async def test_missing_sensor_or_explicit_pause_stop_is_not_overwritten(self):
        gateway, control = self.setup_control()
        await control.update([], set(), enabled=False, advance=True)
        self.assertEqual(gateway.fleet['a']['status'], 'EMERGENCY_STOP')
        await control.stop_all('SENSOR_TIMEOUT')
        self.assertEqual(gateway.fleet['a']['stop_reason'], 'SENSOR_TIMEOUT')
        self.assertEqual(gateway.fleet['a']['path'], [])

    async def test_fresh_clear_frame_can_resume_after_transient_stop(self):
        gateway, control = self.setup_control()
        await control.stop_all('SENSOR_TIMEOUT')
        await control.update([], set(), advance=True, step_dt=1.)
        self.assertEqual(gateway.fleet['a']['pos'], [1, 0])
        self.assertEqual(gateway.fleet['a']['status'], 'MOVING')

    async def test_hardware_is_never_advanced_by_simulation(self):
        gateway, _ = self.setup_control()
        gateway.fleet['a'].update(mode='HARDWARE_ESP32', path=[(0, 0), (1, 0)])
        gateway.step_simulated_agvs()
        self.assertEqual(gateway.fleet['a']['pos'], [0, 0])

    async def test_simulated_path_is_consumed_once_per_step(self):
        gateway, _ = self.setup_control()
        gateway.fleet['a']['path'] = [(0, 0), (1, 0), (2, 0)]
        gateway.step_simulated_agvs()
        gateway.step_simulated_agvs()
        self.assertEqual(gateway.fleet['a']['pos'], [2, 0])

    async def test_hardware_requires_fresh_valid_localization(self):
        gateway, control = self.setup_control()
        gateway.fleet['a']['mode'] = 'HARDWARE_ESP32'
        gateway.connections['a'] = object()
        await control.update([], set())
        self.assertEqual(gateway.fleet['a']['status'], 'EMERGENCY_STOP')
        self.assertFalse(gateway.update_telemetry('a', {'pos':[0,0], 'radial_velocity_mps':float('nan')}))
        self.assertTrue(gateway.update_telemetry('a', dict(pos=[0,0], estimated_range_m=10.,
            radial_velocity_mps=0., timestamp=time.time())))
        await control.update([], set())
        self.assertEqual(gateway.fleet['a']['status'], 'MOVING')

    async def test_disconnect_stays_stopped_instead_of_becoming_a_simulated_vehicle(self):
        gateway, _ = self.setup_control()
        gateway.fleet['a']['mode'] = 'HARDWARE_ESP32'
        gateway.unregister_esp32('a')
        self.assertNotEqual(gateway.fleet['a']['mode'], 'SIMULATED')
        self.assertEqual(gateway.fleet['a']['status'], 'EMERGENCY_STOP')

    async def test_dispatch_failure_cancels_every_motion_before_simulation_step(self):
        gateway, control = self.setup_control()
        gateway.fleet['b'] = dict(gateway.fleet['a'], id='b', pos=[0,1], goal=[5,1], estimated_range_m=30.)
        async def fail_first_move(agv_id, command):
            return not (agv_id == 'a' and command['cmd'] == 'PATH_UPDATE')
        gateway.send_command.side_effect = fail_first_move
        before = {k: list(a['pos']) for k, a in gateway.fleet.items()}
        await control.update([], set(), advance=True)
        self.assertEqual(before, {k: a['pos'] for k, a in gateway.fleet.items()})
        self.assertTrue(all(a['status']=='EMERGENCY_STOP' for a in gateway.fleet.values()))

    async def test_registration_or_pose_change_during_dispatch_invalidates_plan(self):
        for change in ('registration', 'pose'):
            with self.subTest(change=change):
                gateway, control = self.setup_control()
                gateway.fleet['a']['mode'] = 'HARDWARE_ESP32'
                gateway.connections['a'] = object()
                gateway.update_telemetry('a', dict(pos=[0,0], estimated_range_m=10., radial_velocity_mps=0., timestamp=time.time()))
                gateway.fleet['b'] = dict(gateway.fleet['a'], id='b', mode='SIMULATED', pos=[0,1], goal=[5,1], estimated_range_m=30.)
                if change == 'pose':
                    gateway.fleet['b']['mode'] = 'HARDWARE_ESP32'
                    gateway.connections['b'] = object()
                    gateway.update_telemetry('b', dict(pos=[0,1], estimated_range_m=30., radial_velocity_mps=0., timestamp=time.time()))
                entered, release = asyncio.Event(), asyncio.Event()
                async def gated_send(agv_id, command):
                    if agv_id == 'a' and command['cmd']=='PATH_UPDATE':
                        entered.set()
                        await release.wait()
                    return True
                gateway.send_command.side_effect = gated_send
                task = asyncio.create_task(control.update([], set(), advance=True))
                await asyncio.wait_for(entered.wait(), 1)
                if change == 'registration':
                    ws = AsyncMock()
                    await gateway.register_esp32('b', ws)
                else:
                    gateway.update_telemetry('b', dict(pos=[4,1], estimated_range_m=30., radial_velocity_mps=0., timestamp=time.time()))
                release.set()
                await asyncio.wait_for(task, 1)
                self.assertFalse(any(c.args[0]=='b' and c.args[1]['cmd']=='PATH_UPDATE' for c in gateway.send_command.await_args_list))
                self.assertTrue(all(a['status']=='EMERGENCY_STOP' for a in gateway.fleet.values()))

    async def test_resuming_hardware_is_checked_for_freshness_after_each_await(self):
        gateway, control = self.setup_control()
        gateway.fleet['b'] = dict(gateway.fleet['a'], id='b', pos=[0,1], goal=[5,1], estimated_range_m=30.)
        for agv_id, agv in gateway.fleet.items():
            agv.update(mode='HARDWARE_ESP32', radial_velocity_mps=0.)
            gateway.connections[agv_id] = object()
        gateway.fleet['b']['stop_reason'] = 'WAITING_FOR_LOCALIZATION'
        b_age = [.28]
        gateway.motion_age = lambda agv_id: b_age[0] if agv_id=='b' else 0.
        async def delayed_a(agv_id, command):
            if agv_id=='a' and command['cmd']=='PATH_UPDATE':
                b_age[0] = .32
            return True
        gateway.send_command.side_effect = delayed_a
        await control.update([], set(), advance=True)
        self.assertFalse(any(c.args[0]=='b' and c.args[1]['cmd']=='PATH_UPDATE' for c in gateway.send_command.await_args_list))
        self.assertTrue(all(a['status']=='EMERGENCY_STOP' for a in gateway.fleet.values()))
