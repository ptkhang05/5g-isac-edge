# 📐 Phương pháp giải & Các thuật toán lõi — 5G-ISAC-EDGE

Tài liệu này mô tả chi tiết cơ sở toán học, quy trình xử lý tín hiệu (DSP) và các thuật toán Edge AI được cài đặt trong mã nguồn dự án `5g-isac-edge`.

---

## 1. Tổng quan bài toán kỹ thuật

Hệ thống giải quyết đồng thời hai bài toán trên cùng một hạ tầng vô tuyến 5G NR (băng tần **n78 – 3.5 GHz**):
1. **Sensing (Cảm biến vô tuyến):** Dùng chính sóng OFDM phát đi để thu tín hiệu phản xạ (echo), tách nhiễu tự giao thoa, ước lượng khoảng cách ($R$) và vận tốc xuyên tâm ($v$) của AGV và vật cản không hợp tác (non-cooperative targets như công nhân, container rơi).
2. **Communication & Control (Truyền thông & Điều phối):** Theo dõi quỹ đạo đa mục tiêu bằng Kalman Filter và tối ưu lộ trình tránh va chạm cho đội xe AGV theo thời gian thực.

---

## 2. Tầng Vật lý (PHY): Thuật toán 5G-ISAC Signal Processing

### 2.1. Dạng sóng đồng tích hợp (Dual-function 5G NR OFDM Waveform)

Khung truyền OFDM gồm $M$ ký tự (symbols) theo thời gian và $N_c$ sóng mang con (subcarriers) theo tần số. Tín hiệu phát miền tần số tại subcarrier $k$ và symbol $m$ là $X[k, m]$ (điều chế QPSK/16-QAM mang dữ liệu điều khiển AGV).

Các thông số vật lý quyết định độ phân giải radar:
- **Độ phân giải khoảng cách (Range Resolution):**
  $$\Delta R = \frac{c}{2 B}$$
  Với băng thông $B = N_c \cdot \Delta f$ (ví dụ $B = 10\text{ MHz}$ trên USRP B210 $\Rightarrow \Delta R = 15\text{ m}$; hoặc dùng siêu phân giải/nội suy pha để theo dõi dịch chuyển sub-meter trong phòng lab).
- **Khoảng cách tối đa không nhập nhằng (Unambiguous Range):**
  $$R_{\max} = \frac{c}{2 \Delta f}$$
- **Độ phân giải vận tốc (Velocity Resolution):**
  $$\Delta v = \frac{\lambda}{2 M T_{\text{sym}}}$$
  Với tần số sóng mang $f_c = 3.5\text{ GHz} \Rightarrow \lambda = \frac{c}{f_c} \approx 0.0857\text{ m}$.

---

### 2.2. Triệt nhiễu tự giao thoa & Clutter tĩnh (SIC & Static Clutter Removal)

Trong cấu hình quasi-monostatic (2 anten TX và RX đặt cạnh nhau trên cùng USRP B210), tín hiệu thu $Y_{\text{raw}}[k, m]$ bị lấn át bởi tín hiệu rò rỉ trực tiếp từ TX sang RX ($H_{\text{SI}}$) và phản xạ từ tường/container đứng yên ($H_{\text{static}}$):

$$Y_{\text{raw}}[k, m] = \left(H_{\text{SI}}[k] + H_{\text{static}}[k] + \sum_{p=1}^{P} \alpha_p e^{-j 2\pi k \Delta f \tau_p} e^{j 2\pi m T_{\text{sym}} f_{D,p}}\right) X[k, m] + W[k, m]$$

**Phương pháp xử lý 2 bước:**
1. **Regularized MMSE Channel Estimation (Khử dữ liệu truyền thông & chống khuếch đại nhiễu):**
   $$Z[k, m] = \frac{Y_{\text{raw}}[k, m] \cdot X^*[k, m]}{|X[k, m]|^2 + \lambda_{\text{reg}}}$$
   Phép chia chuẩn hóa MMSE giúp loại bỏ pha ngẫu nhiên của dữ liệu QPSK/16-QAM mà không làm bùng nổ nhiễu ở các điểm chòm sao biên độ nhỏ tại vùng SNR thấp.
2. **Static Clutter Removal (Triệt nền tĩnh theo trục Slow-Time):**
   Thành phần rò rỉ trực tiếp và vật cản đứng yên không có dịch chuyển Doppler ($f_D = 0$), do đó không đổi qua các symbol $m$. Ta trừ đi trung bình theo trục thời gian (Mean Subtraction / MTI Filter):
   $$\tilde{Z}[k, m] = Z[k, m] - \frac{1}{M} \sum_{m'=0}^{M-1} Z[k, m']$$

---

### 2.3. Bản đồ Range-Doppler bằng 2D-FFT

Sau khi có ma trận $\tilde{Z} \in \mathbb{C}^{N_c \times M}$:
1. Áp dụng **cửa sổ Hann/Hamming** theo cả 2 chiều để giảm búp phụ (sidelobe leakage).
2. **IFFT dọc theo trục tần số ($k$)** (kèm Zero-padding $N_{\text{fft}} \ge 4 N_c$ để làm mịn đỉnh phổ) $\rightarrow$ thu được **Range Profile**.
3. **FFT dọc theo trục thời gian ($m$)** (kèm Zero-padding $M_{\text{fft}} \ge 4 M$) $\rightarrow$ thu được **Doppler Profile**.

$$\text{RD}[r, d] = \left| \sum_{m=0}^{M-1} \left( \frac{1}{N_c} \sum_{k=0}^{N_c-1} \tilde{Z}[k, m] \, w[k, m] \, e^{j 2\pi \frac{k r}{N_{\text{fft}}}} \right) e^{-j 2\pi \frac{m d}{M_{\text{fft}}}} \right|^2$$

---

### 2.4. Phát hiện mục tiêu thích nghi (2D CA-CFAR)

Thay vì dùng ngưỡng cố định dễ gây báo động giả khi nhiễu nền thay đổi, hệ thống sử dụng **2D Cell-Averaging Constant False Alarm Rate (CA-CFAR)**:
- Với mỗi ô kiểm tra (Cell Under Test - CUT) tại $(r, d)$, định nghĩa vùng bảo vệ (**Guard Cells**) xung quanh để tránh năng lượng mục tiêu rò rỉ làm tăng ngưỡng, và vùng huấn luyện (**Training Cells**) bao ngoài.
- Ước lượng công suất nhiễu nền cục bộ:
  $$\hat{P}_n = \frac{1}{N_{\text{train}}} \sum_{(i, j) \in \text{Train}} \text{RD}[i, j]$$
- Hệ số ngưỡng $\alpha$ ứng với xác suất báo động giả mong muốn $P_{\text{fa}}$ (ví dụ $P_{\text{fa}} = 10^{-4}$):
  $$\alpha = N_{\text{train}} \left( P_{\text{fa}}^{-1 / N_{\text{train}}} - 1 \right)$$
- Kết luận có mục tiêu nếu: $\text{RD}[r, d] > \alpha \cdot \hat{P}_n$.
- Sau CFAR, thực hiện **Non-Maximum Suppression (NMS)** để gom cụm các điểm lân cận thành một mục tiêu duy nhất với tọa độ $(R_i, v_i, \text{SNR}_i)$.

---

## 3. Tầng Edge AI: Theo dõi Đa mục tiêu (Multi-Target Tracking)

Dữ liệu từ CFAR ở từng khung hình có thể bị nhiễu hoặc mất dấu nhất thời. Module `tracker.py` sử dụng **Linear Kalman Filter** cho từng mục tiêu được theo dõi:

- **Vector trạng thái:** $\mathbf{x}_t = [r_t, v_t]^T$ (hoặc $[x_t, y_t, v_{x,t}, v_{y,t}]^T$ trong không gian 2D của bãi container).
- **Mô hình chuyển động vận tốc không đổi (Constant Velocity Model):**
  $$\mathbf{x}_{t|t-1} = \mathbf{F} \mathbf{x}_{t-1} + \mathbf{w}_t, \quad \mathbf{F} = \begin{bmatrix} 1 & \Delta t \\ 0 & 1 \end{bmatrix}$$
- **Bước Dự đoán (Predict):**
  $$\mathbf{P}_{t|t-1} = \mathbf{F} \mathbf{P}_{t-1} \mathbf{F}^T + \mathbf{Q}$$
- **Liên kết dữ liệu (Data Association):** Dùng **Global Nearest Neighbor (GNN)** giải bài toán ghép cặp tối ưu toàn cục bằng thuật toán **Hungarian (`linear_sum_assignment`)** trên ma trận chi phí **khoảng cách Mahalanobis** kết hợp cổng kiểm tra (Gating); xác nhận track khi xuất hiện liên tiếp $K_{\text{init}} = 3$ khung hình (`min_hits = 3`), và xóa track nếu mất dấu quá $K_{\text{lost}} = 5$ khung hình (`max_misses = 5`).
- **Bước Cập nhật (Update):**
  $$\mathbf{K}_t = \mathbf{P}_{t|t-1} \mathbf{H}^T (\mathbf{H} \mathbf{P}_{t|t-1} \mathbf{H}^T + \mathbf{R})^{-1}$$
  $$\mathbf{x}_t = \mathbf{x}_{t|t-1} + \mathbf{K}_t (\mathbf{z}_t - \mathbf{H} \mathbf{x}_{t|t-1})$$

---

## 4. Tầng Điều phối: Lập lộ trình & Bảo vệ An toàn (Fleet Orchestration)

### 4.1. Bản đồ lưới động (Dynamic Occupancy Grid)
Không gian bãi container được rời rạc hóa thành lưới $W \times H$:
- **Ô tĩnh (`STATIC_OBSTACLE`):** Vị trí các block container cố định.
- **Ô động (`DYNAMIC_OBSTACLE`):** Cập nhật liên tục từ các track mục tiêu không xác định (công nhân, vật cản mới) do 5G-ISAC phát hiện, kèm vùng đệm an toàn (Safety Inflation Radius).

### 4.2. Thuật toán tìm đường đa xe Space-Time A* (Prioritized Multi-AGV Planning)
Mỗi AGV cần di chuyển từ $S = (x_s, y_s)$ đến đích $G = (x_g, y_g)$ trên không gian trạng thái mở rộng theo thời gian $(x, y, t)$:
- Hàm chi phí: $f(x, y, t) = t + h(x, y)$ với $h(x, y)$ là khoảng cách Manhattan tới đích, cho phép hành động đứng chờ `(0, 0)` tại chỗ để nhường đường.
- **Bảng đặt chỗ không gian–thời gian (`plan_fleet`):** Lập lịch tuần tự theo mức ưu tiên, ghi nhận các đỉnh đã chiếm `(x, y, t)` và cạnh hoán đổi `(cur, nxt, t)` để triệt tiêu hoàn toàn va chạm đối đầu và va chạm nút giao giữa các AGV.
- Khi ISAC phát hiện vật cản động nằm trên lộ trình hiện tại, `fleet_orchestrator.py` lập tức kích hoạt tái lập lộ trình toàn đội xe và gửi lệnh cập nhật xuống ESP32.

### 4.3. Giám sát An toàn URLLC (Safety Guard & Time-to-Collision)
Đối với mỗi cặp (AGV, Vật thể phát hiện bởi ISAC):
- Tính **Time-to-Collision (TTC):**
  $$\text{TTC} = \frac{d_{\text{rel}}}{v_{\text{closing}}} \quad (\text{khi } v_{\text{closing}} > 0)$$
- Nếu $d_{\text{rel}} < d_{\text{crit}}$ hoặc $\text{TTC} < \text{TTC}_{\text{crit}}$ (ví dụ $< 1.5\text{ s}$):
  - Edge Server gửi ngay lệnh `EMERGENCY_STOP` ưu tiên cao xuống AGV (mô phỏng luồng URLLC) trước khi cảm biến siêu âm tầm ngắn trên xe kịp chạm ngưỡng nguy hiểm.

---

## 5. Phương pháp Đánh giá & Benchmark (ISAC vs No-ISAC)

Hệ thống ghi nhận log vào SQLite (`database.py`) để xuất các chỉ số so sánh định lượng trên Dashboard:

| Chỉ số (Metric) | Không có ISAC (Onboard Ultrasonic Only) | Có 5G-ISAC-EDGE |
|---|---|---|
| **Tầm phát hiện vật cản** | Ngắn (~0.5 – 2 m, bị che khuất bởi container) | Toàn vùng phủ sóng trạm 5G (Line-of-Sight & multi-target) |
| **Thời gian phản ứng (Reaction Time)** | Chỉ phản ứng khi sát vật cản $\rightarrow$ phanh gấp | Phát hiện sớm từ xa $\rightarrow$ điều chỉnh lộ trình mượt (Re-routing) |
| **Khả năng điều phối đa xe** | Độc lập, dễ kẹt cục bộ (Deadlock) | Toàn cục (Global view), tránh xung đột chéo |
| **Xử lý khi mất 5G** | — | Tự động chuyển về chế độ `FALLBACK_ONBOARD` bằng cảm biến siêu âm |
