# Cài đặt và chạy benchmark

Chạy các lệnh từ thư mục gốc repository sau khi clone. Kích hoạt môi trường Python theo README gốc. Không cần USRP, ESP32 hoặc backend đang chạy.

## Cài thư viện

```sh
python -m pip install -r 5g-isac-edge/benchmarks/research/requirements.txt
```

## Kiểm tra trước khi chạy

```sh
python -B -m unittest discover -s 5g-isac-edge/benchmarks/research/tests -v
python -B 5g-isac-edge/benchmarks/research/run_research.py --smoke
```

`--smoke` chạy một seed và ít tình huống để kiểm tra bộ đo. Không dùng kết quả smoke để chọn thuật toán.

## Chạy đầy đủ

```sh
python -B 5g-isac-edge/benchmarks/research/run_research.py --seeds 30
```

Để chạy riêng từng phần:

```sh
python -B 5g-isac-edge/benchmarks/research/run_research.py --suite phy --seeds 30
python -B 5g-isac-edge/benchmarks/research/run_research.py --suite tracking --seeds 30
python -B 5g-isac-edge/benchmarks/research/run_research.py --suite planning --seeds 30 --planner-budget-s 1
python -B 5g-isac-edge/benchmarks/research/run_research.py --suite safety --seeds 30
```

Khi so sánh trước/sau cập nhật, dùng `legacy_runtime` cho code gốc tại commit `6bbd103` và `runtime_current` cho code ứng dụng hiện tại trong các suite planning/safety. Giữ cùng seed và kiểm tra hash/commit trong metadata. ZIP cũ vẫn gắn với phiên bản source tại thời điểm chạy.

Thêm `--start-seed 30` để dùng dải seed khác. Đổi `--planner-budget-s` để tăng budget mỗi lần lập kế hoạch. Đóng chương trình tải CPU nặng và giữ cùng thread settings khi so sánh; runner ghi lại cấu hình trong metadata.

## Lấy kết quả

Runner in đường dẫn thư mục kết quả và file ZIP. Mặc định chúng nằm trong `5g-isac-edge/benchmarks/research/results/`, được Git bỏ qua. Mỗi lần chạy tạo thư mục mới.

Gửi file ZIP vừa sinh để phân tích:

- `raw.csv`: chỉ số từng seed/phương pháp, hash đầu vào.
- `summary.csv`: tổng hợp, số mẫu hợp lệ, khoảng tin cậy.
- `paired_deltas.csv`: ứng viên trừ baseline trên cùng seed; dấu âm có tốt hay không tùy metric.
- `status_counts.csv`: số lần hoàn tất, timeout, thất bại hoặc path không hợp lệ.
- `metadata.json`: tham số, phiên bản, commit, hash source, trạng thái `completed`.
- `manifest.json`: SHA-256 của các file kết quả.

Chỉ phân tích lần chạy có `completed: true`. Khi lệnh lỗi, giữ ZIP và gửi kèm thông báo terminal. RMSE trống nghĩa là không có cặp ghép hợp lệ; không thay bằng 0. Xem recall/FP/FN/GOSPA cùng RMSE và success rate trước chi phí tìm đường. Simulation không phải phép đo radio hoặc phanh thực tế.
