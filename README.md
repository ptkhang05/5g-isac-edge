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

Backend mặc định chạy bãi container tổng hợp 120 × 75 m với hai AGV. Không cần terminal RF để xe chạy; terminal 1 cung cấp phần chẩn đoán RF riêng. Nút **Synthetic sensing: WIDE / LOCAL** chuyển cảm biến 2D mô phỏng giữa phạm vi 35 m và cảm biến gần 2 m tính từ thân xe. Khi LOCAL, xe giảm tốc để phù hợp tầm quan sát. Đường nét đứt là tuyến dự kiến và đường bao cảm biến; không phải phép đo vị trí 2D từ sóng RF. Bãi mặc định chạy 8× để trình diễn nhanh; chọn 1× để quan sát thời gian thực. Pause đóng băng đồng hồ mô phỏng; các nút 1×/4×/8× thay tốc độ đồng hồ, giữ bước vật lý 50 ms.

Xe tự thực hiện lấy/trả container, chờ cẩu và đi sạc. Dashboard hiển thị pin, pha nhiệm vụ, tốc độ, quãng đường và lý do chờ. Dùng **Lane control → Close lane / Reopen lane** để thử khóa đường: tuyến đã được chiếm được chạy hết trước, tuyến mới tránh làn khóa. Xe chờ nếu không có đường hợp lệ. Các AGV chạy đồng thời khi hành lang tuyến không giao nhau. Tuyến có phần đường dùng chung phải chờ reservation được giải phóng khi xe trước đến trạm. Vạch sang đường có tín hiệu nhường giữa xe và pedestrian, hiển thị ngay trên bản đồ. Đây là cấu hình bảo thủ của prototype, không phải mô hình thông lượng cảng đã hiệu chuẩn. Thông số kích thước, động học, năng lượng và cảm biến được lưu cùng lần chạy; sửa các mặc định ở `yard_simulation.py` nếu cần tạo kịch bản khác.

Nhấn **Export CSV + Figures** để tải ZIP gồm:

- `logs.csv`: toàn bộ lịch sử track RF đã lưu, kể cả phiên trước; `figures/` chứa figure range, velocity, SNR và CSV điểm vẽ. Figure chọn tối đa 12 track và 2.000 điểm/track; CSV đầy đủ không bị rút gọn.
- `yard/telemetry.csv`: lịch sử vận hành bãi được lấy mẫu mỗi giây mô phỏng, không phụ thuộc tab dashboard. `jobs.csv`, `events.csv`, `config.csv` chứa nhiệm vụ, các chuyển trạng thái và cấu hình/seed theo run ID. Các PNG pin, tốc độ, quãng đường, số nhiệm vụ dùng dữ liệu từ CSV này; `yard/plot_data.csv` giữ đúng điểm vẽ. Figure chọn tối đa 12 chuỗi xe/run, 2.000 điểm/chuỗi; CSV giữ toàn bộ bản ghi đã lưu tại mốc export.

Backend tự tạo/cập nhật SQLite cục bộ; giữ database nếu muốn giữ lịch sử. Bản ghi sau mốc bắt đầu tải nằm trong lần export tiếp theo. `/api/logs/export.csv` vẫn tải CSV track RF riêng. Dashboard chỉ giữ 150 observation RF để hiển thị. Khi chưa có dữ liệu, figure ghi rõ trạng thái trống. Không thể khôi phục các bản ghi từ trước khi cài tính năng lưu lịch sử.

Khi cập nhật code, chạy lại lệnh cài requirements rồi khởi động lại backend, ISAC node và dashboard. Để đổi seed, đặt biến môi trường trước khi chạy backend, ví dụ PowerShell:

```powershell
$env:YARD_SEED = '42'
```

Nếu backend chạy ở địa chỉ/cổng khác, đặt `VITE_EDGE_API_URL` trong file `5g-isac-edge/dashboard/.env.local`, rồi khởi động lại Vite. Ví dụ cho backend cục bộ cổng 8001:

```dotenv
VITE_EDGE_API_URL=http://localhost:8001
```

## 3. Firmware ESP32 (tùy chọn)

Chế độ bãi tổng hợp từ chối kết nối xe thật. Để chạy chế độ RF/điều khiển ESP32 hoặc demo lưới cũ, đặt biến môi trường rồi khởi động lại backend:

```powershell
$env:YARD_SIMULATION = '0'
```

Trên Linux/macOS dùng `export YARD_SIMULATION=0`. Để quay lại bãi mới, đặt giá trị `1`. Chế độ cũ cần nguồn RF hợp lệ liên tục; mất dữ liệu thì xe dừng. Khi ISAC OFF, giữ ISAC node ở simulation để cung cấp cảnh cho cảm biến gần mô phỏng.

Copy `5g-isac-edge/agv_firmware/src/config_local.example.h` thành `config_local.h` trong cùng thư mục. Điền SSID, mật khẩu, IP máy backend và mã AGV. Git bỏ qua file này.

Để ESP32 kết nối qua LAN, chạy backend với `--host 0.0.0.0` và cho phép kết nối cổng 8000 trong mạng của bạn.

```sh
python -m pip install platformio
python -m platformio run --project-dir 5g-isac-edge/agv_firmware
python -m platformio run --project-dir 5g-isac-edge/agv_firmware --target upload
```

Firmware hiện điều khiển mô hình động cơ tiến/dừng, chưa tự định vị hoặc bám đường lưới. Backend giữ ESP32 dừng sau khi kết nối cho tới khi có nguồn định vị ngoài gửi telemetry hợp lệ qua `/ws/agv/{AGV_ID}`. Nguồn định vị cần đồng bộ đồng hồ với backend và gửi dữ liệu thường xuyên hơn 0,3 giây:

```python
import time
telemetry = {
    "pos": [1, 5],                       # Ô lưới x,y của xe
    "estimated_range_m": 10.0,           # Khoảng cách tới trạm cảm biến
    "radial_velocity_mps": 0.0,          # Dương: xa dần trạm; âm: tiến gần trạm
    "timestamp": time.time(),
}
```

Chỉ thêm `self_track_id` khi nguồn định vị đã xác định chắc track tương ứng với xe. Firmware tự dừng khi mất kết nối, lệnh quá 1 giây hoặc cảm biến siêu âm không hợp lệ/gặp vật cản gần.

## 4. Chạy benchmark

Làm theo [hướng dẫn benchmark](5g-isac-edge/benchmarks/research/README.md).

Để chạy so sánh Wide/Local trong bãi metric mới:

```sh
python -B 5g-isac-edge/benchmarks/yard/run.py --duration 1200 --seeds 1 2 3 --output results/yard
```

Mặc định benchmark dùng bãi 120 × 75 m; thêm `--layout-scale 1` để chạy bãi 160 × 100 m. Mỗi seed chạy 1.200 giây mô phỏng ở mỗi chế độ, lưu CSV telemetry, cấu hình, jobs/events và `summary.json`. Dùng `--no-obstacles` để kiểm tra vận hành không có pedestrian. So sánh này gồm cả thay đổi cảm biến và giới hạn tốc độ Local; không diễn giải chênh lệch thành hiệu quả 5G đã đo thực tế.

## 5. Build dashboard

```sh
npm --prefix 5g-isac-edge/dashboard run build
```

## 6. Kiểm tra sau cập nhật

```sh
python -B -m unittest discover -s 5g-isac-edge/tests -v
python -B -m unittest discover -s 5g-isac-edge/benchmarks/research/tests -v
```

Test firmware guard biên dịch bằng `g++` nếu có, và được bỏ qua nếu thiếu trình biên dịch. Test mạng dùng cổng cục bộ tự cấp và database tạm, không kết nối AGV thật.
