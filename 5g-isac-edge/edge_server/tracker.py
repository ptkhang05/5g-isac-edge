"""Multi-Target Kalman Filter Tracker (GNN Hungarian + Mahalanobis Gating) cho 5G-ISAC."""
from dataclasses import dataclass
from typing import Dict, List
import numpy as np
from scipy.optimize import linear_sum_assignment


@dataclass
class KalmanTrack:
    track_id: int
    state: np.ndarray  # [range_m, velocity_mps]
    cov: np.ndarray
    hits: int = 1
    misses: int = 0
    snr_db: float = 0.0

    def predict(self, dt: float) -> None:
        F = np.array([[1.0, dt], [0.0, 1.0]])
        Q = np.diag([0.15, 0.25])
        self.state = F @ self.state
        self.cov = F @ self.cov @ F.T + Q

    def update(self, z: np.ndarray, snr_db: float) -> None:
        H = np.eye(2)
        R = np.diag([0.5, 0.3])
        y = z - H @ self.state
        S = H @ self.cov @ H.T + R
        K = self.cov @ H.T @ np.linalg.inv(S)
        self.state = self.state + K @ y
        self.cov = (np.eye(2) - K @ H) @ self.cov
        self.hits += 1
        self.misses = 0
        self.snr_db = snr_db


class MultiTargetTracker:
    """Global Nearest Neighbor (Hungarian + Mahalanobis Gating) da chon tu Benchmark Phan 4."""

    def __init__(self, gate_threshold: float = 4.0, max_misses: int = 5, min_hits: int = 3):
        self.tracks: Dict[int, KalmanTrack] = {}
        self.next_id = 1
        self.gate_threshold = gate_threshold
        self.max_misses = max_misses
        self.min_hits = min_hits

    def step(self, detections: List[Dict], dt: float = 0.1) -> List[Dict]:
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
                S_inv = np.linalg.inv(H @ trk.cov @ H.T + R)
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
                    self.tracks[tid].update(
                        np.array([det["range_m"], det["velocity_mps"]], dtype=float),
                        det.get("snr_db", 0.0),
                    )
                    matched_dets.add(c)
            unmatched_dets = [j for j in range(len(detections)) if j not in matched_dets]

        # Khoi tao track moi cho cac detection chua ghep cap
        for j in unmatched_dets:
            det = detections[j]
            tid = self.next_id
            self.next_id += 1
            self.tracks[tid] = KalmanTrack(
                track_id=tid,
                state=np.array([det["range_m"], det["velocity_mps"]], dtype=float),
                cov=np.eye(2),
                snr_db=det.get("snr_db", 0.0),
            )

        # Xoa cac track mat dau lau
        for tid in [k for k, t in self.tracks.items() if t.misses > self.max_misses]:
            del self.tracks[tid]

        return [
            {
                "track_id": t.track_id,
                "range_m": round(float(t.state[0]), 2),
                "velocity_mps": round(float(t.state[1]), 2),
                "snr_db": t.snr_db,
                "confirmed": t.hits >= self.min_hits,
            }
            for t in self.tracks.values()
        ]
