# 5G-ISAC-EDGE: Smart Port AGV Orchestration & Radio Sensing

Dự án tham dự **REV WIC 2026** — Điều phối xe tự hành (AGV/AMR) kết hợp cảm biến vô tuyến thông minh (5G-ISAC) tại cảng biển & logistics.

Xem tài liệu chi tiết:
- [5G_ISAC_EDGE_AGV_Blueprint.md](../5G_ISAC_EDGE_AGV_Blueprint.md) — Bài toán, kiến trúc & hướng dẫn cài đặt.
- [5G_ISAC_EDGE_Algorithms.md](../5G_ISAC_EDGE_Algorithms.md) — Cơ sở toán học & thuật toán (OFDM ISAC, SIC, 2D-FFT, CA-CFAR, Kalman Filter, Dynamic A*).

## Chạy nhanh (Simulation Mode — không cần phần cứng)

1. **ISAC Node (Simulator):**
   ```bash
   python isac_node/main.py --mode simulation
   ```
2. **Edge Server:**
   ```bash
   uvicorn edge_server.app:app --host 0.0.0.0 --port 8000 --reload
   ```
3. **Web Dashboard:**
   ```bash
   cd dashboard && npm install && npm run dev
   ```
