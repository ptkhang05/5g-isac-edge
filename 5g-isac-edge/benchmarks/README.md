# Kết quả & Kết luận Benchmark (Phần 4) — `5g-isac-edge`

Tài liệu này chốt kết quả thực nghiệm từ `run_all.py` trên 4 kịch bản chuẩn hóa (cùng điều kiện đầu vào) để chọn thuật toán tối ưu đưa vào tích hợp ở Bước 5.

## 1. Tầng PHY (`bench_phy.py`)
* **2D-FFT + CA-CFAR** chạy trong **6.4 – 8.8 ms/frame** (đáp ứng tốt chu kỳ 10 Hz / 100 ms), đạt $P_d = 1.00$ ở `Case 1` ($\text{SNR} \ge 5\text{ dB}$) và `Case 3` ($\text{SNR} = 15\text{ dB}$).
* **MMSE + 2D-ESPRIT** đạt siêu phân giải vượt trội ở SNR trung bình–cao (`Case 2` @ 15 dB: Range RMSE **0.26 m** so với **6.63 m** của 2D-FFT; `Case 4` @ 15 dB: **2.80 m** so với **9.28 m**), nhưng mất **536 – 759 ms/frame** và suy giảm ở SNR thấp / mục tiêu chậm sát clutter.
* **Quyết định tích hợp:** Dùng **MMSE Regularized CSI + 2D-FFT + CA-CFAR** làm pipeline mặc định real-time (`< 10 ms`), đồng thời bổ sung chế độ tùy chọn **2D-ESPRIT** khi cần phân giải siêu mịn ở SNR cao.

## 2. Tầng Tracking (`bench_tracker.py`)
* Ở môi trường sạch (`Clutter = 0`), **GNN (Hungarian + Mahalanobis)** vượt trội `Greedy NN` trên cả 4 test cases (đặc biệt `Case 3 CloseParallel`: OSPA **0.31 m** vs **0.54 m**), với thời gian chỉ **0.14 – 0.31 ms/frame**.
* Khi tăng clutter ($\lambda = 2, 5$), ngưỡng xác nhận `hits >= 2` làm tăng `Card Err` của GNN; cần nâng ngưỡng xác nhận lên `hits >= 3` kết hợp Mahalanobis gating.
* **Quyết định tích hợp:** Thay `Greedy NN` bằng **GNN (Hungarian + Mahalanobis)** trong `edge_server/tracker.py`.

## 3. Tầng Điều phối Đội xe (`bench_mapf_safety.py`)
* **Space-Time A\* (Prioritized)** giảm va chạm rõ rệt so với `Independent A*` và `RHCR-Windowed A* (W=6)` trên cùng `Makespan`:
  * `Head-on 2 AGVs`: **0.00** va chạm (**100%** conflict-free) vs 1.00.
  * `Dynamic Blockade 4 AGVs`: **0.00** va chạm (**100%** conflict-free) vs 3.00.
  * `Random Seeds 12 AGVs`: **1.60** va chạm trung bình vs **8.60** (`Independent A*`).
  * Thời gian thực thi chỉ **1.3 – 5.7 ms**.
* **Quyết định tích hợp:** Tích hợp **Space-Time A\*** (`plan_fleet`) vào `edge_server/fleet_orchestrator.py`.

## 4. Tầng An toàn NLOS (`bench_mapf_safety.py`)
* Ở vận tốc AGV `3.0 m/s` + công nhân `1.8 m/s`, cảm biến siêu âm (`2.0 m`) rơi vào `COLLISION_RISK` ($\text{TTC} = 0.42\text{ s} < d_{\text{stop}} = 2.55\text{ m}$), trong khi **5G-ISAC-EDGE** (`8.0–15.0 m`) luôn đạt `SAFE_REROUTE` ($\text{TTC} = 1.67–3.12\text{ s}$).
