"""Counterfactual 1D braking plant; no industrial safety certification implied."""
import hashlib
import json
from pathlib import Path
import sys
import time
import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from edge_server.safety_monitor import SafetyMonitor
from legacy_runtime import LegacySafetyMonitor


def braking_distance(speed, delay, decel, margin=0):
    if speed < 0 or delay < 0 or decel <= 0 or margin < 0:
        raise ValueError('Invalid braking parameters')
    return speed*delay+speed**2/(2*decel)+margin


def should_stop(policy, gap, closing, ego_speed, age, actuator_delay=.15, decel=2.5, sigma=.2):
    if gap is None or age > .3:
        return True
    # Compensate timestamp age; no future ground truth is supplied.
    predicted = gap-closing*age
    if policy == 'signed_ttc':
        return predicted < .7 or (closing > 0 and predicted/closing < 1.5)
    if policy == 'braking_margin':
        return predicted < braking_distance(ego_speed, actuator_delay, decel, .7+3*sigma)
    raise ValueError('Unknown policy')


def rollout(seed, policy, sensor_range, scenario):
    scenarios = {
        'stationary_fast': (3., 0., 10., .15, .05),
        'stationary_slow': (1.5, 0., 10., .15, .05),
        'moving_same_way': (3., 1., 10., .2, .1),
        'receding': (1.5, 2.5, 2.2, .15, .05),
        'stale_dropouts': (3., 0., 10., .35, .4),
    }
    speed, obstacle_v, obstacle_x, sensor_delay, drop = scenarios[scenario]
    rng = np.random.default_rng(np.random.SeedSequence([400, seed]))
    dt, horizon, actuator, decel, radius = .02, 8., .15, 2.5, .7
    steps = int(horizon/dt)
    noises = rng.normal(0, .2, steps)
    drops = rng.random(steps) < drop
    digest = hashlib.sha256(noises.tobytes()+drops.tobytes()+json.dumps(scenarios[scenario]).encode()).hexdigest()
    ego, history, observations, alarm_at, min_gap = 0., [], [], None, float('inf')
    initial_speed = speed
    monitor = LegacySafetyMonitor() if policy == 'legacy_runtime' else SafetyMonitor()
    policy_times = []
    warning_ttc = None
    collision = False
    for i in range(steps):
        now = i*dt
        gap = obstacle_x-ego
        min_gap = min(min_gap, gap)
        collision |= gap <= radius
        history.append((gap, obstacle_x))
        lag = max(1, int(round(sensor_delay/dt)))
        source = i-lag
        if source >= 0 and not drops[source] and 0 <= history[source][0] <= sensor_range:
            observations.append((source*dt, history[source][0]+noises[source], history[source][1]+noises[source]))
        start = time.perf_counter()
        if policy in ('runtime_current', 'legacy_runtime'):
            tracks = [] if not observations else [dict(track_id=1, range_m=observations[-1][2], velocity_mps=obstacle_v,
                       confirmed=True, age_s=now-observations[-1][0])]
            stop = bool(monitor.evaluate({'ego': {'estimated_range_m': ego, 'radial_velocity_mps': speed}}, tracks, True))
        else:
            # Before an object enters sensor range, no observation is expected.
            # Once observations begin, missing/stale data invoke the fallback.
            stop = should_stop(policy, observations[-1][1] if observations else None,
                speed-obstacle_v, speed, now-observations[-1][0] if observations else 0) if observations else False
        policy_times.append((time.perf_counter()-start)*1000)
        if stop and alarm_at is None:
            alarm_at = now
            warning_ttc = gap/(speed-obstacle_v) if speed > obstacle_v else None
        if alarm_at is not None and now >= alarm_at+actuator:
            new_speed = max(0., speed-decel*dt)
            ego += .5*(speed+new_speed)*dt
            speed = new_speed
        else:
            ego += speed*dt
        obstacle_x += obstacle_v*dt
    return dict(dataset_hash=digest, status='ok', collision=int(collision), stopped=int(alarm_at is not None),
                false_stop=int(alarm_at is not None and obstacle_v >= initial_speed),
                min_gap_m=min_gap, warning_ttc_s=warning_ttc,
                p95_compute_ms=float(np.percentile(policy_times, 95)))


def run(seeds, smoke=False):
    cases = ['stationary_fast', 'receding'] if smoke else ['stationary_fast', 'stationary_slow', 'moving_same_way', 'receding', 'stale_dropouts']
    for scenario in cases:
        for sensor, distance in [('onboard_assumed_2m', 2.), ('infrastructure_assumed_15m', 15.)]:
            for seed in seeds:
                for method in ('legacy_runtime', 'runtime_current', 'signed_ttc', 'braking_margin'):
                    yield dict(suite='safety', scenario=scenario, profile=sensor, method=method, seed=seed,
                               **rollout(seed, method, distance, scenario))
