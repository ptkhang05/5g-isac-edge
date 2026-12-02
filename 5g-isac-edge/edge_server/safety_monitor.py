"""Signed radial TTC guard selected by the simulation benchmark.

Positive radial velocity means increasing distance from the sensing station.
Radial separation is a 1D proxy, not proof of a 2D collision or URLLC latency.
"""
import math
from typing import Dict, List


class SafetyMonitor:
    def __init__(self, critical_dist_m: float = 0.7, critical_ttc_s: float = 1.5,
                 max_age_s: float = 0.3):
        if any(not math.isfinite(x) or x <= 0 for x in (critical_dist_m, critical_ttc_s, max_age_s)):
            raise ValueError('Safety thresholds must be finite and positive')
        self.critical_dist_m = critical_dist_m
        self.critical_ttc_s = critical_ttc_s
        self.max_age_s = max_age_s

    @staticmethod
    def stop_event(agv_id, reason, track_id=0, distance_m=None, ttc_s=None):
        return dict(agv_id=agv_id, track_id=track_id, severity='CRITICAL',
                    distance_m=None if distance_m is None else round(distance_m, 2),
                    ttc_s=None if ttc_s is None else round(ttc_s, 2),
                    action='EMERGENCY_STOP', reason=reason)

    @staticmethod
    def _motion(record, range_key, velocity_key):
        r, v, age = float(record[range_key]), float(record[velocity_key]), float(record.get('age_s', 0.))
        measured_age = float(record.get('measurement_age_s', age))
        if not all(math.isfinite(x) for x in (r, v, age, measured_age)) or r < 0 or min(age, measured_age) < 0:
            raise ValueError('Invalid radial state')
        return r, v, age, measured_age

    def evaluate(
        self,
        agvs: Dict[str, Dict],
        isac_tracks: List[Dict],
        isac_enabled: bool = True,
    ) -> List[Dict]:
        """Project timestamped states once; fail closed on stale/unknown motion.

        age_s describes the state's timestamp. measurement_age_s additionally
        describes the supporting detection, even when a tracker has predicted
        its state forward. An explicit self_track_id is the only self exclusion.
        """
        alerts: List[Dict] = []
        if not isac_enabled:
            return alerts

        for agv_id, agv in agvs.items():
            try:
                er, ev, ea, em = self._motion(agv, 'estimated_range_m', 'radial_velocity_mps')
            except (KeyError, TypeError, ValueError):
                alerts.append(self.stop_event(agv_id, 'INVALID_EGO_MOTION'))
                continue
            if max(ea, em) > self.max_age_s:
                alerts.append(self.stop_event(agv_id, 'STALE_EGO_MOTION'))
                continue
            for trk in isac_tracks:
                if not trk.get("confirmed"):
                    continue
                if agv.get('self_track_id') is not None and agv['self_track_id'] == trk['track_id']:
                    continue
                try:
                    tr, tv, ta, tm = self._motion(trk, 'range_m', 'velocity_mps')
                except (KeyError, TypeError, ValueError):
                    alerts.append(self.stop_event(agv_id, 'INVALID_TRACK', trk.get('track_id', 0)))
                    continue
                if max(ta, tm) > self.max_age_s:
                    alerts.append(self.stop_event(agv_id, 'STALE_TRACK', trk['track_id']))
                    continue
                gap = (tr+tv*ta)-(er+ev*ea)
                closing_v = (ev-tv) if gap >= 0 else (tv-ev)
                dist = abs(gap)
                # An age-projected crossing is treated as an immediate hazard.
                if (tr-er)*gap <= 0 and (ev-tv)*(tr-er) > 0:
                    dist, closing_v = 0., abs(ev-tv)
                ttc = dist/closing_v if closing_v > 0 else None
                if dist <= self.critical_dist_m or (ttc is not None and ttc < self.critical_ttc_s):
                    alerts.append(self.stop_event(agv_id, 'PROXIMITY' if dist <= self.critical_dist_m else 'CLOSING_TTC',
                                                  trk['track_id'], dist, ttc))
        return alerts
