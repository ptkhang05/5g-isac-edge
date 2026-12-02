# Cài đặt và chạy

## Yêu cầu

- Python 3.10 trở lên, Git.
- Node.js 18 trở lên và npm để chạy dashboard.
- PlatformIO và ESP32 nếu chạy firmware.
- UHD Python API nếu dùng USRP; simulation không cần UHD.

## 1. Clone và cài thư viện

```sh
git clone https://github.com/ptkhang05/5g-isac-edge.git
cd 5g-isac-edge
python -m venv .venv
```

Kích hoạt môi trường trên PowerShell:

```powershell
.\.venv\Scripts\Activate.ps1
```

Trên Linux/macOS:

```sh
source .venv/bin/activate
```

Các lệnh bên dưới chạy từ thư mục gốc vừa clone. Kích hoạt cùng môi trường Python trong mỗi terminal mới.

```sh
python -m pip install -r 5g-isac-edge/isac_node/requirements.txt
python -m pip install -r 5g-isac-edge/edge_server/requirements.txt
npm --prefix 5g-isac-edge/dashboard ci
```

Nếu PowerShell chặn `npm.ps1`, dùng `npm.cmd` thay `npm`.

## 2. Chạy simulation

Terminal 1:

```sh
python 5g-isac-edge/isac_node/main.py --mode simulation
```

Terminal 2:

```sh
python -m uvicorn edge_server.app:app --app-dir 5g-isac-edge --host 127.0.0.1 --port 8000
```

Terminal 3:

```sh
npm --prefix 5g-isac-edge/dashboard run dev
```

Mở [dashboard](http://localhost:5173), [API](http://localhost:8000/docs).

## 3. Firmware ESP32 (tùy chọn)

Copy `5g-isac-edge/agv_firmware/src/config_local.example.h` thành `config_local.h` trong cùng thư mục. Điền SSID, mật khẩu, IP máy backend và mã AGV. Git bỏ qua file này.

Để ESP32 kết nối qua LAN, chạy backend với `--host 0.0.0.0` và cho phép kết nối cổng 8000 trong mạng của bạn.

```sh
python -m pip install platformio
python -m platformio run --project-dir 5g-isac-edge/agv_firmware
python -m platformio run --project-dir 5g-isac-edge/agv_firmware --target upload
```

## 4. Chạy benchmark

Làm theo [hướng dẫn benchmark](5g-isac-edge/benchmarks/research/README.md).

## 5. Build dashboard

```sh
npm --prefix 5g-isac-edge/dashboard run build
```
