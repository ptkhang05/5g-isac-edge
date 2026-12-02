"""Benchmark Tang Tracking (Scenario 2 - Multi-Case):
So sanh cung dieu kien tren 4 test cases (nhieu clutter lambda={0, 2, 5}):
  - Case 1: Crossing Targets (Pd=0.90)
  - Case 2: Target Birth & Death (muc tieu xuat hien/bien mat giua chung, Pd=0.90)
  - Case 3: Close Parallel + Low Pd (2 muc tieu song song cach 1.5m, Pd=0.75)
  - Case 4: Maneuvering / Accelerating Target (van toc bien thien hinh sin, Pd=0.90)
"""
import os
import sys
import time
import numpy as np
from scipy.optimize import linear_sum_assignment

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "edge_server")))
from tracker import MultiTargetTracker, KalmanTrack


class GNNTracker(MultiTargetTracker):
    """Global Nearest Neighbor dung Hungarian + Khoang cach Mahalanobis."""

    def step(self, detections, dt: float = 0.1):
        for trk in self.tracks.values():
            trk.predict(dt)
            trk.misses += 1

        trk_ids = list(self.tracks.keys())
        unmatched_dets = list(range(len(detections)))

        if trk_ids and detections:
            H = np.eye(2)
            R = np.diag([0.5, 0.3])
            cost = np.full((len(trk_ids), len(detections)), 1e6)
            for i, tid in enumerate(trk_ids):
                trk = self.tracks[tid]
                S = H @ trk.cov @ H.T + R
                S_inv = np.linalg.inv(S)
                for j, det in enumerate(detections):
                    z = np.array([det["range_m"], det["velocity_mps"]])
                    y = z - H @ trk.state
                    maha = float(np.sqrt(y.T @ S_inv @ y))
                    if maha <= self.gate_threshold:
                        cost[i, j] = maha

            row_ind, col_ind = linear_sum_assignment(cost)
            matched_dets = set()
            for r, c in zip(row_ind, col_ind):
                if cost[r, c] < 1e5:
                    tid = trk_ids[r]
                    det = detections[c]
                    self.tracks[tid].update(np.array([det["range_m"], det["velocity_mps"]]), det["snr_db"])
                    matched_dets.add(c)
            unmatched_dets = [j for j in range(len(detections)) if j not in matched_dets]

        for j in unmatched_dets:
            det = detections[j]
            tid = self.next_id
            self.next_id += 1
            self.tracks[tid] = KalmanTrack(
                track_id=tid,
                state=np.array([det["range_m"], det["velocity_mps"]], dtype=float),
                cov=np.eye(2),
                snr_db=det["snr_db"],
            )

        for tid in [k for k, t in self.tracks.items() if t.misses > self.max_misses]:
            del self.tracks[tid]

        return [
            {
                "track_id": t.track_id,
                "range_m": round(float(t.state[0]), 2),
                "velocity_mps": round(float(t.state[1]), 2),
                "confirmed": t.hits >= 2,
            }
            for t in self.tracks.values()
        ]


class GMPHDTracker:
    """Gaussian Mixture PHD Filter gon nhe cho [range_m, velocity_mps]."""

    def __init__(self, clutter_rate: float = 2.0, pd: float = 0.90):
        self.components = []
        self.ps = 0.95
        self.pd = pd
        self.clutter_density = max(clutter_rate, 0.1) / (30.0 * 10.0)

    def step(self, detections, dt: float = 0.1):
        F = np.array([[1.0, dt], [0.0, 1.0]])
        Q = np.diag([0.15, 0.25])
        H = np.eye(2)
        R = np.diag([0.5, 0.3])

        pred = [(self.ps * w, F @ m, F @ P @ F.T + Q) for w, m, P in self.components]
        for det in detections:
            pred.append((0.15, np.array([det["range_m"], det["velocity_mps"]]), np.diag([1.0, 1.0])))

        updated = [((1.0 - self.pd) * w, m, P) for w, m, P in pred]
        for det in detections:
            z = np.array([det["range_m"], det["velocity_mps"]])
            w_terms, m_terms, P_terms = [], [], []
            for w, m, P in pred:
                S = H @ P @ H.T + R
                S_inv = np.linalg.inv(S)
                y = z - H @ m
                likelihood = np.exp(-0.5 * (y.T @ S_inv @ y)) / (2 * np.pi * np.sqrt(np.linalg.det(S)))
                K = P @ H.T @ S_inv
                w_terms.append(self.pd * w * likelihood)
                m_terms.append(m + K @ y)
                P_terms.append((np.eye(2) - K @ H) @ P)
            denom = self.clutter_density + sum(w_terms)
            for wt, mt, Pt in zip(w_terms, m_terms, P_terms):
                updated.append((wt / denom, mt, Pt))

        updated = [(w, m, P) for w, m, P in updated if w > 1e-3]
        updated.sort(key=lambda x: x[0], reverse=True)
        self.components = updated[:30]

        return [
            {"range_m": float(m[0]), "velocity_mps": float(m[1]), "confirmed": True}
            for w, m, _ in self.components
            if w > 0.5
        ]


def ospa_distance(gt_states: np.ndarray, est_states: np.ndarray, c: float = 5.0) -> float:
    m, n = len(gt_states), len(est_states)
    if m == 0 and n == 0:
        return 0.0
    if m == 0 or n == 0:
        return c
    if m > n:
        gt_states, est_states = est_states, gt_states
        m, n = n, m
    cost = np.zeros((m, n))
    for i in range(m):
        for j in range(n):
            cost[i, j] = min(c, float(np.linalg.norm(gt_states[i] - est_states[j])))
    r_ind, c_ind = linear_sum_assignment(cost)
    return float((cost[r_ind, c_ind].sum() + c * (n - m)) / n)


def build_case_gt(case_name: str, t: int, dt: float) -> np.ndarray:
    sec = t * dt
    if case_name == "Case1_Crossing":
        return np.array([[8.0 + 1.5 * sec, 1.5], [22.0 - 1.5 * sec, -1.5]])
    if case_name == "Case2_BirthDeath":
        rows = [[6.0 + 1.2 * sec, 1.2]]
        if 15 <= t <= 75:
            rows.append([20.0 - 1.0 * (t - 15) * dt, -1.0])
        if 35 <= t <= 95:
            rows.append([12.0 + 0.8 * (t - 35) * dt, 0.8])
        return np.array(rows)
    if case_name == "Case3_CloseParallel":
        return np.array([[10.0 + 1.2 * sec, 1.2], [11.5 + 1.2 * sec, 1.2]])
    # Case4_Maneuvering
    r1 = 14.0 + 5.0 * np.sin(0.6 * sec)
    v1 = 5.0 * 0.6 * np.cos(0.6 * sec)
    r2 = 18.0 - 4.0 * np.cos(0.5 * sec)
    v2 = 4.0 * 0.5 * np.sin(0.5 * sec)
    return np.array([[r1, v1], [r2, v2]])


def run_tracker_benchmark(frames: int = 100):
    rng = np.random.default_rng(7)
    dt = 0.1
    cases = [
        ("Case1_Crossing", 0.90),
        ("Case2_BirthDeath", 0.90),
        ("Case3_CloseParallel", 0.75),
        ("Case4_Maneuvering", 0.90),
    ]

    for case_name, pd in cases:
        print(f"\n=== TRACKING BENCHMARK: {case_name} (Pd={pd:.2f}, {frames} frames) ===")
        print(f"{'Clutter':>7} | {'Method':<24} | {'OSPA(m)':>8} | {'Card Err':>8} | {'Time(ms)':>8}")
        print("-" * 68)

        for lam in [0, 2, 5]:
            dataset = []
            for t in range(frames):
                gt = build_case_gt(case_name, t, dt)
                dets = []
                for g in gt:
                    if rng.random() < pd:
                        dets.append(
                            {
                                "range_m": float(g[0] + rng.normal(0, 0.4)),
                                "velocity_mps": float(g[1] + rng.normal(0, 0.25)),
                                "snr_db": 15.0,
                            }
                        )
                for _ in range(rng.poisson(lam)):
                    dets.append(
                        {
                            "range_m": float(rng.uniform(2.0, 28.0)),
                            "velocity_mps": float(rng.uniform(-4.0, 4.0)),
                            "snr_db": 8.0,
                        }
                    )
                dataset.append((gt, dets))

            trackers = {
                "Greedy NN (Baseline)": MultiTargetTracker(),
                "GNN (Hungarian+Maha)": GNNTracker(),
                "GM-PHD": GMPHDTracker(clutter_rate=float(lam), pd=pd),
            }

            for name, trk in trackers.items():
                ospas, card_errs, times = [], [], []
                for gt, dets in dataset:
                    t0 = time.perf_counter()
                    res = trk.step(dets, dt=dt)
                    times.append((time.perf_counter() - t0) * 1000.0)
                    est = np.array([[r["range_m"], r["velocity_mps"]] for r in res if r.get("confirmed", True)])
                    ospas.append(ospa_distance(gt, est))
                    card_errs.append(abs(len(est) - len(gt)))
                print(f"{lam:>7} | {name:<24} | {np.mean(ospas):>8.2f} | {np.mean(card_errs):>8.2f} | {np.mean(times):>8.3f}")


if __name__ == "__main__":
    run_tracker_benchmark()
