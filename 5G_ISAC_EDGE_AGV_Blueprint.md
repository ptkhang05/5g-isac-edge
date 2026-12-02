# 🚢 5G-ISAC-EDGE: Hệ thống Điều phối Xe tự hành (AGV/AMR) & Cảm biến Vô tuyến Thông minh cho Cảng biển

> **Cuộc thi:** REV WIC 2026 — Đổi mới sáng tạo trong ứng dụng công nghệ 5G  
> **Track:** Track 2 — Cảng biển, Logistics & Chuỗi cung ứng  
> **Công nghệ lõi:** 5G NR (n78 - 3.5 GHz) · ISAC (Integrated Sensing and Communication) · Edge AI · Digital Twin

---

## 1. Xây dựng bài toán (Problem Statement)

### 1.1. Bối cảnh thực tiễn tại Việt Nam (Số liệu cập nhật 2024–2026)

Ngành cảng biển và logistics Việt Nam đang tăng trưởng mạnh nhưng đối mặt với áp lực quá tải hạ tầng, chi phí cao và rủi ro an toàn lao động:

- **Sản lượng hàng hóa & container:** Năm 2024, tổng sản lượng hàng hóa thông qua cảng biển Việt Nam đạt **864,4 triệu tấn**, trong đó hàng container đạt khoảng **29,9 triệu TEU** ([tradlinx.com](https://tradlinx.com)).
- **Trọng điểm Hải Phòng & TP.HCM:**
  - Cảng Hải Phòng đạt **~7,1 triệu TEU** năm 2024 và tăng lên **>8,2 triệu TEU** năm 2025, xếp hạng **26 toàn cầu** theo bảng xếp hạng cảng container lớn nhất thế giới của Lloyd's List 2026 ([haiphong.gov.vn](https://haiphong.gov.vn); [saigonnewport.com.vn](https://saigonnewport.com.vn)).
  - Cảng Cát Lái (TP.HCM) thường xuyên vận hành ở mức **>90% công suất thiết kế**, gây ùn ứ cục bộ tại bãi container (container yard) ([mnshipping.com.vn](https://mnshipping.com.vn)).
- **Chi phí logistics cao:** Chi phí logistics của Việt Nam hiện chiếm khoảng **16–17% GDP**, cao hơn đáng kể so với mức trung bình toàn cầu (**10–12% GDP**) ([World Bank LPI](https://worldbank.org); [logistics.gov.vn](https://logistics.gov.vn); [vir.com.vn](https://vir.com.vn)).
- **An toàn lao động:** Theo Bộ Lao động - Thương binh và Xã hội (MOLISA), năm 2024 cả nước ghi nhận **8.286 vụ tai nạn lao động**, làm **727 người tử vong**, thiệt hại kinh tế **>43 nghìn tỷ VND** (~1,68 tỷ USD); trong đó nguyên nhân từ phía người sử dụng lao động (thiếu quy trình an toàn, thiết bị/cảnh báo kém) chiếm **46,9%** ([vnanet.vn](https://vnanet.vn)).
- **Hạ tầng 5G & Cảng thông minh sẵn sàng:** Terminal HHIT (Hateco Hải Phòng) khánh thành đầu năm 2025 là cảng container thông minh và xanh đầu tiên tại miền Bắc, hợp tác cùng APM Terminals để đón tàu siêu lớn 18.000–20.000 TEU ([vietnam-briefing.com](https://vietnam-briefing.com); [apmterminals.com](https://apmterminals.com)). Đồng thời, Hải Phòng đã thí điểm triển khai trạm BTS 5G cho cảng biển theo tinh thần Nghị quyết 57-NQ/TW ([nhandan.vn](https://nhandan.vn)).

### 1.2. Khoảng trống công nghệ (Technology Gap)

Trong bãi container, xe tự hành (AGV/AMR) cần hai năng lực đồng thời:
1. **Truyền thông độ trễ cực thấp (URLLC)** để nhận lệnh điều phối thời gian thực.
2. **Nhận thức môi trường (Sensing)** để phát hiện vật cản tĩnh (container xếp chồng) và vật thể động (công nhân, xe khác).

**Hạn chế của giải pháp hiện tại:**
- Nếu dùng **Wi-Fi / 4G + LiDAR/Camera riêng lẻ**: Tốn kém chi phí đầu tư & bảo trì hệ thống cảm biến gắn trên từng xe/cột; Camera và LiDAR suy giảm hiệu năng mạnh trong điều kiện thời tiết cảng biển (mưa lớn, sương mù, bụi, ban đêm).
- **Wi-Fi / 4G thuần túy** không có khả năng cảm biến vô tuyến tích hợp.

### 1.3. Giải pháp 5G-ISAC-EDGE

Tận dụng **ISAC (Integrated Sensing and Communication)** — một trong 3 trụ cột của **5G-Advanced (3GPP Release 19)**:
- **Cùng một sóng OFDM 5G NR (băng tần n78 - 3.5 GHz)** phát từ trạm gốc (USRP B210) vừa **truyền dữ liệu điều khiển** cho đội xe AGV, vừa **thu tín hiệu phản xạ (echo)** để tính toán bản đồ **Range-Doppler (khoảng cách - vận tốc)** theo thời gian thực.
- **Edge AI Server** xử lý dữ liệu Range-Doppler, lọc nhiễu tự giao thoa (SIC), theo dõi đa mục tiêu (Kalman Filter), phát hiện nguy cơ va chạm và tái lập lộ trình (Path Planning) cho đội xe AGV với độ trễ thấp, đồng thời trực quan hóa trên **Digital Twin Dashboard**.

---

## 2. Kiến trúc hệ thống & Source Code

### 2.1. Sơ đồ luồng dữ liệu

```mermaid
flowchart LR
    subgraph Yard["🏗️ Container Yard (Mô hình)"]
        AGV["AGV/AMR (ESP32 + Motor)"]
        OBS["Vật cản / Công nhân"]
    end

    subgraph ISAC["📡 5G-ISAC Node (USRP B210)"]
        TX["OFDM 5G NR TX (3.5 GHz)"]
        RX["Echo RX"]
        DSP["DSP: SIC + 2D-FFT Range-Doppler + CFAR"]
    end

    subgraph Edge["💻 Edge Server (FastAPI + AI)"]
        TRK["GNN Kalman Tracker (Hungarian)"]
        FLT["Fleet Orchestrator (Space-Time A*)"]
        SAF["Safety & Collision Guard"]
    end

    subgraph UI["🌐 Web Dashboard"]
        RD["Range-Doppler Heatmap"]
        DT["Digital Twin 2D/3D"]
    end

    TX -->|"5G NR Waveform"| AGV & OBS
    AGV & OBS -->|"RF Echo"| RX
    RX --> DSP -->|"Detections (Range, Velocity, SNR)"| TRK
    TRK --> FLT & SAF
    FLT -->|"Path / Velocity Commands"| AGV
    SAF -->|"Emergency Stop (URLLC)"| AGV
    DSP & TRK & FLT -->|"WebSocket"| RD & DT
```

### 2.2. Cấu trúc thư mục Source Code

```text
5g-isac-edge/
├── README.md
├── .env.example
├── docker-compose.yml              # Tùy chọn chạy Edge Server + Dashboard
│
├── isac_node/                      # [Module 1] Xử lý tín hiệu 5G-ISAC & USRP
│   ├── requirements.txt
│   ├── config.py                   # Cấu hình tần số (3.5 GHz), bandwidth, FFT size
│   ├── usrp_driver.py              # Giao tiếp UHD (USRP B210) TX/RX đồng bộ
│   ├── ofdm_waveform.py            # Tạo khung truyền 5G NR OFDM (PSS/SSS + Data)
│   ├── dsp_pipeline.py             # MMSE CSI, Static Clutter Removal, 2D-FFT, CA-CFAR
│   ├── simulator.py                # Chế độ giả lập / phát lại IQ data (không cần USRP)
│   └── main.py                     # Stream kết quả Range-Doppler qua ZMQ/WebSocket
│
├── edge_server/                    # [Module 2] Edge AI, Điều phối & Backend API
│   ├── requirements.txt
│   ├── app.py                      # FastAPI server + WebSocket hub
│   ├── tracker.py                  # Kalman Filter + GNN (Hungarian/Mahalanobis)
│   ├── fleet_orchestrator.py       # Thuật toán Space-Time A* đa AGV tránh va chạm
│   ├── safety_monitor.py           # Giám sát khoảng cách an toàn & phanh khẩn cấp
│   ├── agv_gateway.py              # Giao tiếp MQTT/WebSocket với đội xe ESP32
│   └── database.py                 # SQLite lưu telemetry, cảnh báo & benchmark
│
├── agv_firmware/                   # [Module 3] Firmware cho AGV mô hình (ESP32)
│   ├── platformio.ini              # Hoặc dùng Arduino IDE
│   └── src/
│       ├── main.cpp                # Kết nối Wi-Fi/5G-bridge, nhận lệnh điều khiển
│       ├── motor_control.cpp       # Điều khiển PWM L298N / TB6612FNG
│       └── fallback_sensor.cpp     # Đọc cảm biến siêu âm HC-SR04 (dự phòng)
│
├── dashboard/                      # [Module 4] Giao diện Digital Twin & Giám sát
│   ├── package.json
│   ├── vite.config.ts
│   └── src/
│       ├── App.tsx
│       ├── components/
│       │   ├── RangeDopplerMap.tsx # Biểu đồ nhiệt Range-Doppler real-time
│       │   ├── YardDigitalTwin.tsx # Bản đồ 2D/3D bãi container & vị trí AGV
│       │   ├── FleetControl.tsx    # Bảng điều khiển, trạng thái AGV & cảnh báo
│       │   └── BenchmarkPanel.tsx  # So sánh hiệu năng: Có ISAC vs Không có ISAC
│       └── hooks/
│           └── useWebSocket.ts
│
├── benchmarks/                     # Bộ thực nghiệm so sánh thuật toán (PHY, Tracking, MAPF, Safety)
│   ├── bench_phy.py
│   ├── bench_tracker.py
│   ├── bench_mapf_safety.py
│   └── run_all.py
│
└── data/                           # Dữ liệu mẫu
    └── sample_iq_recordings/       # File IQ ghi sẵn để test offline
```

---

## 3. Hướng dẫn Set Up & Chạy Project

### 3.1. Yêu cầu môi trường

- **Hệ điều hành:** Ubuntu 22.04+ (khuyến nghị cho UHD/USRP hiệu năng cao) hoặc Windows 10/11.
- **Phần mềm:**
  - Python `3.10+`
  - Node.js `18+` & `npm`
  - UHD (USRP Hardware Driver) `4.x` *(chỉ cần khi chạy với USRP B210 thật)*
  - PlatformIO hoặc Arduino IDE *(để nạp code cho ESP32)*
- **Phần cứng (cho Demo thật):**
  - 1× USRP B210 + 2× Anten SMA 3.5 GHz (đặt cách nhau 30–50 cm theo cấu hình quasi-monostatic).
  - 2× Robot car kit ESP32 (AGV mô hình).

---

### 3.2. Bước 1: Khởi tạo môi trường Python (ISAC Node & Edge Server)

```bash
# Di chuyển vào thư mục project
cd D:\RevWic\5g-isac-edge

# Tạo và kích hoạt virtual environment
python -m venv .venv

# Trên Windows (PowerShell):
.\.venv\Scripts\Activate.ps1
# Trên Ubuntu/Linux:
# source .venv/bin/activate

# Cài đặt thư viện cho ISAC Node và Edge Server
pip install -r isac_node/requirements.txt
pip install -r edge_server/requirements.txt
```

> **Các thư viện chính trong `requirements.txt`:** `numpy`, `scipy`, `fastapi`, `uvicorn`, `websockets`, `pyzmq`, `filterpy` (Kalman Filter), `paho-mqtt`, `sqlalchemy`.

---

### 3.3. Bước 2: Chạy ISAC Node (Chọn 1 trong 2 chế độ)

#### Chế độ A: Simulation / Playback Mode (Chạy ngay không cần USRP)
Dùng để phát triển thuật toán, test Digital Twin và kiểm thử hệ thống bất kỳ lúc nào:
```bash
python isac_node/main.py --mode simulation --target-speed 0.8
```

#### Chế độ B: Hardware Mode (Với USRP B210 thật)
1. Kiểm tra kết nối USRP B210:
   ```bash
   uhd_find_devices
   ```
2. Chạy node phát sóng OFDM 3.5 GHz & thu echo:
   ```bash
   python isac_node/main.py --mode usrp --freq 3.5e9 --samp-rate 10e6 --tx-gain 50 --rx-gain 45
   ```

---

### 3.4. Bước 3: Chạy Edge Server (Backend & Fleet AI)

Mở terminal mới (vẫn kích hoạt `.venv`):
```bash
cd edge_server
uvicorn app:app --host 0.0.0.0 --port 8000 --reload
```
*(Hoặc chạy trực tiếp từ thư mục gốc `5g-isac-edge/`: `uvicorn edge_server.app:app --host 0.0.0.0 --port 8000 --reload`)*
- API Docs (Swagger): `http://localhost:8000/docs`
- WebSocket stream: `ws://localhost:8000/ws/telemetry`

---

### 3.5. Bước 4: Chạy Web Dashboard (Digital Twin)

> **Lưu ý:** Nếu PowerShell báo lỗi `npm : The term 'npm' is not recognized`, máy chưa có Node.js. Cài đặt nhanh trên Windows bằng lệnh sau rồi **mở lại PowerShell mới**:
> ```powershell
> winget install OpenJS.NodeJS.LTS
> ```
> *(Hoặc tải bộ cài trực tiếp tại [nodejs.org](https://nodejs.org/))*

Mở terminal mới:
```bash
cd dashboard
npm install
npm run dev
```
*(Nếu PowerShell báo lỗi `npm.ps1 cannot be loaded because running scripts is disabled`, hãy chạy `Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser` hoặc thay `npm` bằng `npm.cmd`, ví dụ `npm.cmd install` và `npm.cmd run dev`.)*
Truy cập giao diện tại: `http://localhost:5173`

---

### 3.6. Bước 5: Nạp Firmware cho AGV mô hình (ESP32)

1. Mở thư mục `agv_firmware/` bằng VS Code (cài extension **PlatformIO**).
2. Cấu hình Wi-Fi SSID, Password và IP của máy tính chạy `edge_server` trong `agv_firmware/src/main.cpp`.
3. Kết nối ESP32 qua cáp USB và nhấn **Upload**.
4. Khi khởi động, AGV sẽ tự động đăng ký với `edge_server` và hiển thị trạng thái `ONLINE` trên Dashboard.

---

## 4. Kịch bản Demo & Đánh giá (Benchmark)

Để chứng minh giá trị của **5G-ISAC** trước ban giám khảo, thực hiện kịch bản so sánh trực tiếp trên Dashboard:

1. **Pha 1 — Hoạt động bình thường (5G-ISAC ON):**
   - USRP phát sóng 5G NR 3.5 GHz. Range-Doppler Map hiển thị rõ vị trí và vận tốc của AGV mô hình đang di chuyển.
2. **Pha 2 — Xuất hiện vật cản bất ngờ (Non-cooperative target):**
   - Đặt vật cản hoặc người di chuyển cắt ngang lộ trình AGV.
   - Hệ thống ISAC phát hiện mục tiêu mới từ sóng phản xạ → Edge Server kích hoạt `safety_monitor` (dừng khẩn cấp) và `fleet_orchestrator` tính lại đường đi mới tránh vật cản.
3. **Pha 3 — So sánh (ISAC vs No-ISAC):**
   - **Không có ISAC:** AGV chỉ dựa vào cảm biến siêu âm tầm ngắn gắn trên xe, chỉ phát hiện khi đã tiến rất sát vật cản, không có cái nhìn toàn cục của bãi container.
   - **Có 5G-ISAC:** Hạ tầng 5G phát hiện sớm toàn bộ vật thể trong vùng phủ sóng, tối ưu điều phối đa xe và giảm thiểu rủi ro va chạm.
