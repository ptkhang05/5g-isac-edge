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

Nhấn **Export CSV + Figures** trên dashboard để tải ZIP gồm `logs.csv` và ba figure PNG range, velocity, SNR theo thời gian. Figure được vẽ từ chính CSV trong ZIP; dữ liệu điểm vẽ ở `figures/plot_data.csv`, danh tính session/generation/track và quy tắc chọn ở `manifest.json`. Để dễ đọc, figure chọn tối đa 12 track có nhiều observation nhất và tối đa 2.000 điểm/track (giữ điểm đầu/cuối); CSV không bị rút gọn. Không có track thì figure ghi rõ chưa có dữ liệu. Endpoint `/api/logs/export.csv` vẫn tải CSV riêng. CSV chứa toàn bộ lịch sử track đã được backend lưu, kể cả các phiên trước và khi không mở dashboard. Backend tự tạo/cập nhật database SQLite cục bộ khi khởi động; không xóa database nếu muốn giữ lịch sử. File CSV giữ timestamp nguồn ở UTC, mã phiên và thế hệ tracker để phân biệt track ID được dùng lại. Bản ghi mới phát sinh sau lúc bắt đầu tải sẽ có trong lần tải tiếp theo. Dashboard chỉ hiển thị 150 bản ghi gần nhất; CSV không bị giới hạn này và vẫn kèm KPI hiện tại cùng tối đa 200 sự kiện an toàn gần nhất. Track trước khi cài bản hỗ trợ lưu lịch sử không thể khôi phục.

Khi cập nhật code, chạy lại lệnh cài `edge_server/requirements.txt` rồi khởi động lại backend, ISAC node và dashboard. Backend giữ xe dừng khi tạm dừng, mất luồng dữ liệu hoặc không tìm được đường hợp lệ; xe chạy lại khi nhận được dữ liệu mới và đường hợp lệ.

Dùng nút **5G-ISAC: OFF** để chạy chế độ không hỗ trợ ISAC. AGV mô phỏng vẫn đi theo lộ trình và dừng khi cảm biến gần mô phỏng thấy vật cản phía trước trong 2 m; không dùng track ISAC để tránh từ xa. Đây là mô hình cảm biến lý tưởng dùng cảnh mô phỏng, chưa phải phép đo siêu âm thật. Giữ terminal simulation chạy cả khi OFF vì nó cấp cảnh và nhịp cập nhật cho demo; sau khi chuyển ON/OFF, xe chờ frame mới trước khi chạy tiếp. Khi nâng cấp từ bản cũ, cần khởi động lại cả ISAC node để có dữ liệu cảnh cho chế độ OFF.

Nếu backend chạy ở địa chỉ/cổng khác, đặt `VITE_EDGE_API_URL` trong file `5g-isac-edge/dashboard/.env.local`, rồi khởi động lại Vite. Ví dụ cho backend cục bộ cổng 8001:

```dotenv
VITE_EDGE_API_URL=http://localhost:8001
```

## 3. Firmware ESP32 (tùy chọn)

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
