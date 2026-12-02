"""Matched radial tracking experiments. IMM equations: FilterPy IMM reference.

The two models share CV dynamics and differ in acceleration-noise intensity.
This is not SAFE-IMM, JPDA or a full 2D tracker.
"""
from collections import deque
from pathlib import Path
import hashlib
import json
import sys
import time
import numpy as np
from scipy.optimize import linear_sum_assignment
from metrics import match_detections
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from edge_server.tracker import MultiTargetTracker

R = np.diag([.4**2, .25**2])


class Filter:
    def __init__(self, z, imm):
        self.q = [.25, 3.] if imm else [.8]
        self.x = np.tile(z, (len(self.q), 1)).astype(float)
        self.P = np.tile(np.diag([1., 1.]), (len(self.q), 1, 1))
        self.mu = np.ones(len(self.q))/len(self.q)
        self.transition = np.array([[.98, .02], [.05, .95]]) if imm else np.ones((1, 1))

    def moments(self):
        x = np.sum(self.mu[:, None]*self.x, axis=0)
        P = sum(p*(cov+np.outer(m-x, m-x)) for p, m, cov in zip(self.mu, self.x, self.P))
        return x, P

    def predict(self, dt):
        if dt <= 0:
            raise ValueError('dt must be positive')
        prior = self.mu @ self.transition
        weights = self.mu[:, None]*self.transition/prior[None, :]
        mixed_x = weights.T @ self.x
        mixed_P = np.array([sum(weights[i, j]*(self.P[i]+np.outer(self.x[i]-mixed_x[j], self.x[i]-mixed_x[j]))
                                for i in range(len(self.q))) for j in range(len(self.q))])
        F = np.array([[1., dt], [0., 1.]])
        G = np.array([dt**2/2, dt])
        self.x = mixed_x @ F.T
        self.P = np.array([F@p@F.T+q*q*np.outer(G, G) for p, q in zip(mixed_P, self.q)])
        self.mu = prior

    def update(self, z):
        loglike = []
        for i in range(len(self.q)):
            residual = z-self.x[i]
            S = self.P[i]+R
            K = np.linalg.solve(S, self.P[i].T).T
            self.x[i] += K@residual
            A = np.eye(2)-K
            self.P[i] = A@self.P[i]@A.T+K@R@K.T  # Joseph form
            loglike.append(-.5*(residual@np.linalg.solve(S, residual)+np.linalg.slogdet(S)[1]))
        logw = np.log(np.maximum(self.mu, 1e-300))+loglike
        self.mu = np.exp(logw-np.max(logw))
        self.mu /= self.mu.sum()


class ResearchTracker:
    def __init__(self, imm=False):
        self.imm, self.tracks, self.next_id = imm, {}, 1

    def step(self, detections, dt=.1):
        for track in self.tracks.values():
            track['filter'].predict(dt)
            track['history'].append(False)
            track['misses'] += 1
        ids = list(self.tracks)
        used = set()
        if ids and detections:
            cost = np.full((len(ids), len(detections)), 1e9)
            for i, tid in enumerate(ids):
                x, P = self.tracks[tid]['filter'].moments()
                for j, det in enumerate(detections):
                    e = np.array([det['range_m'], det['velocity_mps']])-x
                    d2 = float(e@np.linalg.solve(P+R, e))
                    if d2 <= 9.21034:  # 99% chi-square, 2 DOF
                        cost[i, j] = d2
            rows, cols = linear_sum_assignment(cost)
            for i, j in zip(rows, cols):
                if cost[i, j] >= 1e8:
                    continue
                track = self.tracks[ids[i]]
                track['filter'].update(np.array([detections[j]['range_m'], detections[j]['velocity_mps']]))
                track['history'][-1] = True
                track['misses'] = 0
                track['confirmed'] |= sum(track['history']) >= 2
                used.add(j)
        for j, det in enumerate(detections):
            if j not in used:
                self.tracks[self.next_id] = dict(filter=Filter([det['range_m'], det['velocity_mps']], self.imm),
                    misses=0, confirmed=False, history=deque([True], maxlen=3))
                self.next_id += 1
        self.tracks = {k: v for k, v in self.tracks.items() if v['misses'] <= 5}
        result = []
        for tid, track in self.tracks.items():
            x, _ = track['filter'].moments()
            result.append(dict(track_id=tid, range_m=float(x[0]), velocity_mps=float(x[1]), confirmed=track['confirmed']))
        return result


def make_dataset(seed, scenario, frames):
    rng = np.random.default_rng(np.random.SeedSequence([200, seed]))
    sequence, sec = [], 0.
    for t in range(frames):
        dt = float(rng.uniform(.06, .18)) if scenario == 'irregular_dt' else .1
        sec += dt
        if scenario == 'maneuver':
            truth = [[1, 15+5*np.sin(.7*sec), 3.5*np.cos(.7*sec)], [2, 36-.5*sec, -.5]]
        else:
            truth = [[1, 10+1.2*sec, 1.2], [2, 28-1.2*sec, -1.2]]
        if scenario == 'birth_death':
            truth = truth[:1] if t < 35 or t >= 100 else truth+[[3, 8+.5*sec, .5]]
        pd = 0 if scenario == 'burst_dropout' and 50 <= t < 65 else .9
        lam = 4 if scenario == 'dense_clutter' else .5
        detections = [dict(range_m=float(r+rng.normal(0, .4)), velocity_mps=float(v+rng.normal(0, .25)), snr_db=15.)
                      for _, r, v in truth if rng.random() < pd]
        for _ in range(rng.poisson(lam)):
            detections.append(dict(range_m=float(rng.uniform(2, 40)), velocity_mps=float(rng.uniform(-4, 4)), snr_db=8.))
        rng.shuffle(detections)
        sequence.append(dict(dt=dt, truth=truth, detections=detections))
    return sequence


def run(seeds, smoke=False):
    cases = ['crossing', 'maneuver'] if smoke else ['crossing', 'maneuver', 'birth_death', 'burst_dropout', 'dense_clutter', 'irregular_dt']
    frames = 40 if smoke else 160
    factories = {'runtime_current': MultiTargetTracker, 'cv_dt_lifecycle': ResearchTracker,
                 'imm_two_q': lambda: ResearchTracker(imm=True)}
    warm = make_dataset(999, 'crossing', 6)
    for factory in factories.values():
        trk = factory()
        for frame in warm:
            trk.step(frame['detections'], frame['dt'])
    for name in cases:
        for seed in seeds:
            dataset = make_dataset(seed, name, frames)
            digest = hashlib.sha256(json.dumps(dataset, sort_keys=True).encode()).hexdigest()
            order = np.random.default_rng(seed).permutation(list(factories))
            for method in order:
                tracker, times, scores, last = factories[method](), [], [], {}
                switches, r_error, v_error = 0, [], []
                for frame in dataset:
                    start = time.perf_counter()
                    tracks = [t for t in tracker.step(frame['detections'], frame['dt']) if t['confirmed']]
                    times.append((time.perf_counter()-start)*1000)
                    truth = np.array([t[1:] for t in frame['truth']]).reshape(-1, 2)
                    est = np.array([[t['range_m'], t['velocity_mps']] for t in tracks]).reshape(-1, 2)
                    score = match_detections(truth, est)
                    active_ids = {t[0] for t in frame['truth']}
                    last = {k: v for k, v in last.items() if k in active_ids}
                    for i, j in score.pop('pairs'):
                        gt_id, trk_id = frame['truth'][i][0], tracks[j]['track_id']
                        switches += int(gt_id in last and last[gt_id] != trk_id)
                        last[gt_id] = trk_id
                        r_error.append((truth[i, 0]-est[j, 0])**2)
                        v_error.append((truth[i, 1]-est[j, 1])**2)
                    scores.append(score)
                totals = {key: sum(s[key] for s in scores) for key in ('tp', 'fp', 'fn')}
                yield dict(suite='tracking', scenario=name, profile='radial_sensor', method=str(method), seed=seed,
                    dataset_hash=digest, status='ok', compute_ms=float(np.mean(times)),
                    p95_compute_ms=float(np.percentile(times, 95)), identity_switches=switches,
                    recall=totals['tp']/(totals['tp']+totals['fn']),
                    precision=totals['tp']/(totals['tp']+totals['fp']) if totals['tp']+totals['fp'] else None,
                    range_rmse_m=float(np.sqrt(np.mean(r_error))) if r_error else None,
                    velocity_rmse_mps=float(np.sqrt(np.mean(v_error))) if v_error else None,
                    gospa_scaled=float(np.mean([s['gospa_scaled'] for s in scores])), **totals)
