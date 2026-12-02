"""Apply one validated fleet plan, preserving stop decisions through dispatch."""
import asyncio
import math
import time


class FleetController:
    def __init__(self, gateway, planner, safety):
        self.gateway, self.planner, self.safety = gateway, planner, safety
        self.lock = asyncio.Lock()

    def _input_signature(self):
        return tuple((i, tuple(a['pos']), tuple(a['goal']), a['mode'],
                      a.get('estimated_range_m'), a.get('radial_velocity_mps'), a.get('self_track_id'),
                      id(self.gateway.connections.get(i)), self.gateway.motion_updates.get(i))
                     for i, a in self.gateway.fleet.items())

    def _dispatch_valid(self, signature, started, sensor_age, moving_ids):
        if signature != self._input_signature():
            return False
        if sensor_age+time.monotonic()-started > self.safety.max_age_s:
            return False
        return all(a['mode']=='SIMULATED' or (i in self.gateway.connections and
                   self.gateway.motion_age(i) <= self.safety.max_age_s)
                   for i, a in self.gateway.fleet.items() if i in moving_ids)

    async def _stop_unlocked(self, reason):
        alerts = []
        for agv_id, agv in self.gateway.fleet.items():
            agv.update(status='EMERGENCY_STOP', path=[], stop_reason=reason)
            if agv['mode'] == 'SIMULATED':
                agv['radial_velocity_mps'] = 0.
            await self.gateway.send_command(agv_id, dict(cmd='EMERGENCY_STOP', status='EMERGENCY_STOP', path=[], reason=reason))
            alerts.append(self.safety.stop_event(agv_id, reason))
        return alerts

    async def stop_all(self, reason):
        async with self.lock:
            return await self._stop_unlocked(reason)

    async def update(self, tracks, dynamic_obstacles, enabled=True, advance=False,
                     step_dt=1., sensor_age_s=0.):
        async with self.lock:
            started = time.monotonic()
            if not enabled:
                return await self._stop_unlocked('ISAC_DISABLED')
            if not math.isfinite(sensor_age_s) or not 0 <= sensor_age_s <= self.safety.max_age_s:
                return await self._stop_unlocked('STALE_SENSOR_FRAME')
            stopped, alerts = set(), []
            for agv_id, agv in self.gateway.fleet.items():
                if agv['mode'] != 'SIMULATED':
                    age = self.gateway.motion_age(agv_id)
                    if agv_id not in self.gateway.connections or age > self.safety.max_age_s:
                        stopped.add(agv_id)
                        alerts.append(self.safety.stop_event(agv_id, 'WAITING_FOR_LOCALIZATION'))
            # Stops are monotonic within one update. Replan around stopped cells
            # until changed route directions cannot introduce another TTC hazard.
            for _ in range(len(self.gateway.fleet)+1):
                fixed_cells = {tuple(self.gateway.fleet[i]['pos']) for i in stopped}
                tasks = {i: (tuple(a['pos']), tuple(a['goal'])) for i, a in self.gateway.fleet.items() if i not in stopped}
                paths = self.planner.plan_fleet(tasks, set(dynamic_obstacles) | fixed_cells)
                if tasks and len(paths) != len(tasks):
                    return alerts+await self._stop_unlocked('NO_SAFE_FLEET_PATH')
                self.gateway.prepare_simulated_motion(paths, step_dt)
                motion = {i: dict(a, age_s=0. if a['mode']=='SIMULATED' else self.gateway.motion_age(i))
                          for i, a in self.gateway.fleet.items() if i not in stopped}
                hazards = self.safety.evaluate(motion, tracks)
                new_stops = {a['agv_id'] for a in hazards}-stopped
                alerts.extend(a for a in hazards if a['agv_id'] in new_stops)
                if not new_stops:
                    break
                stopped.update(new_stops)
            reasons = {a['agv_id']: a['reason'] for a in alerts}
            signature = self._input_signature()
            moving_ids = {i for i, path in paths.items() if i not in stopped and len(path)>1
                          and list(path[1]) != self.gateway.fleet[i]['pos']}
            for agv_id, agv in self.gateway.fleet.items():
                path = paths.get(agv_id, [])
                if agv_id in stopped:
                    reason = reasons[agv_id]
                elif len(path) <= 1:
                    reason = 'AT_GOAL'
                elif list(path[1]) == agv['pos']:
                    reason = 'WAITING_FOR_SLOT'
                else:
                    reason = None
                if reason:
                    agv.update(status='EMERGENCY_STOP', path=path if agv_id not in stopped else [], stop_reason=reason)
                    command = dict(cmd='EMERGENCY_STOP', status='EMERGENCY_STOP', path=[], reason=reason)
                else:
                    if not self._dispatch_valid(signature, started, sensor_age_s, moving_ids):
                        return alerts+await self._stop_unlocked('CONTROL_INPUT_CHANGED_OR_STALE')
                    agv.update(path=path, status='REROUTING' if dynamic_obstacles else 'MOVING', stop_reason=None)
                    command = dict(cmd='PATH_UPDATE', path=path, status=agv['status'])
                delivered = await self.gateway.send_command(agv_id, command)
                if delivered is False:
                    return alerts+await self._stop_unlocked('AGV_COMMAND_FAILED')
            if not self._dispatch_valid(signature, started, sensor_age_s, moving_ids):
                return alerts+await self._stop_unlocked('CONTROL_INPUT_CHANGED_OR_STALE')
            if advance:
                self.gateway.step_simulated_agvs()
            return alerts
