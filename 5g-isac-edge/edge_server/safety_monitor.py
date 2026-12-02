"""Giám sát an toàn URLLC: tính Time-to-Collision (TTC) và phát lệnh phanh khẩn cấp."""
from typing import Dict, List


class SafetyMonitor:
    def __init__(self, critical_dist_m: float = 2.5, critical_ttc_s: float = 1.5):
        self.critical_dist_m = critical_dist_m
        self.critical_ttc_s = critical_ttc_s

    def evaluate(
        self,
        agvs: Dict[str, Dict],
        isac_tracks: List[Dict],
        isac_enabled: bool = True,
    ) -> List[Dict]:
        """Trả về danh sách cảnh báo va chạm theo thời gian thực."""
        alerts: List[Dict] = []
        if not isac_enabled:
            # Khi tắt ISAC, hệ thống hạ tầng mù với non-cooperative targets (chỉ dựa vào cảm biến tầm ngắn trên xe)
            return alerts

        for agv_id, agv in agvs.items():
            agv_range = agv.get("estimated_range_m", 12.0)
            for trk in isac_tracks:
                if not trk.get("confirmed"):
                    continue
                dist = abs(trk["range_m"] - agv_range)
                # Bỏ qua chính bản thân AGV (nếu trùng range)
                if dist < 0.4:
                    continue

                closing_v = max(0.0, abs(trk["velocity_mps"]))
                ttc = dist / closing_v if closing_v > 0.1 else 99.0

                if dist < self.critical_dist_m or ttc < self.critical_ttc_s:
                    alerts.append(
                        {
                            "agv_id": agv_id,
                            "track_id": trk["track_id"],
                            "severity": "CRITICAL",
                            "distance_m": round(dist, 2),
                            "ttc_s": round(ttc, 2),
                            "action": "EMERGENCY_STOP_OR_REROUTE",
                        }
                    )
        return alerts
