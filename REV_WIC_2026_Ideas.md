# 🏆 REV WIC 2026 — 3 Ý tưởng dự thi & Phân tích xếp hạng

> [!NOTE]
> **Cuộc thi:** REV WIC 2026 · Thách thức đổi mới sáng tạo ứng dụng công nghệ vô tuyến
> **Chủ đề 2026:** Đổi mới sáng tạo trong ứng dụng công nghệ 5G
> **Tổ chức:** Hội Vô tuyến – Điện tử Việt Nam (REV)
> **Bảo trợ:** Bộ KH&CN, Cục Tần số vô tuyến điện
> **Deadline đăng ký vòng sơ loại:** 01/12 – 31/12/2026 (hồ sơ ý tưởng tối đa 5 trang)
> **Tài nguyên sẵn có:** USRP (mượn), Thinkpad L14 Gen 6 (Core Ultra 7, 32GB RAM), GPU thuê ngoài

---

## 📌 Tóm tắt yêu cầu cuộc thi

### 5 Track ứng dụng
1. **Sản xuất thông minh, khu công nghiệp** — tự động hóa, an toàn lao động, bảo trì
2. **Cảng, logistics, chuỗi cung ứng** — theo dõi hàng hóa, cold chain, điều phối
3. **Đô thị và giao thông thông minh** — cảnh báo, xe kết nối, giám sát hạ tầng
4. **Nông thôn thông minh, hòa nhập số** — giáo dục, y tế, nông nghiệp, cứu hộ
5. **Lĩnh vực khác** — y tế, môi trường, năng lượng, an ninh mạng...

### Khung chấm điểm chính thức (8 tiêu chí)

| # | Tiêu chí | V1 (Sơ loại) | V2 (Bán kết) | V3 (Chung kết) |
|:-:|----------|:---:|:---:|:---:|
| 1 | Hiểu vấn đề thực tiễn & bối cảnh VN | 15% | 10% | 5% |
| 2 | Hiểu người dùng & bằng chứng xác thực | 15% | 10% | 5% |
| 3 | Tác động xã hội, hòa nhập & bền vững | 15% | 10% | 10% |
| 4 | Giải pháp kỹ thuật & sự phù hợp 5G | 15% | 15% | 10% |
| 5 | Tính sáng tạo & nguyên bản | 15% | 15% | 15% |
| 6 | Đạo đức, an toàn & AI có trách nhiệm | 10% | 5% | 5% |
| 7 | Kế hoạch phát triển, trình bày & phản biện | 10% | 10% | 15% |
| 8 | **Demo/PoC** | **5%** | **25%** | **35%** |

### Yêu cầu kỹ thuật đặc biệt
- **Phải chứng minh vai trò 5G** — so sánh với 4G, Wi-Fi, NB-IoT; không được giả định 5G luôn tối ưu
- **Phải có phương án dự phòng** khi không có 5G coverage/network slicing
- **Demo RF phải tuân thủ quy định tần số VN** (có thể tham vấn Cục Tần số)
- **Simulation được chấp nhận** và không bị chấm thấp hơn hardware tự động
- Dùng AI tool được nhưng phải khai báo và giải thích được sản phẩm

---

## 💡 Ý tưởng 1: AI-Powered Cognitive Spectrum Access cho Nông nghiệp IoT

> **Track 4: Nông thôn thông minh, hòa nhập số**
> **5G Capabilities: mMTC + eMBB**

### Vấn đề thực tế tại Việt Nam
Nông nghiệp VN chiếm ~12% GDP, sử dụng ~30% lực lượng lao động, nhưng canh tác chính xác (precision farming) gần như chưa phổ biến. Vùng nông thôn VN đang triển khai 5G nhưng:

- **Phổ tần hạn chế** — thiết bị IoT nông nghiệp (cảm biến đất, nước, drone) phải chia sẻ phổ tần với các dịch vụ khác tại band 3.5 GHz (n78)
- **Mất kết nối gián đoạn** — nhiễu từ thiết bị công nghiệp lân cận, thời tiết, địa hình đồi núi khiến dữ liệu IoT không liên tục
- **Nông dân không biết tối ưu** — không có hệ thống tự động chọn kênh/thời điểm truyền tốt nhất

**Người dùng mục tiêu:** Hợp tác xã nông nghiệp, trang trại thông minh quy mô vừa, doanh nghiệp IoT nông nghiệp.

### Giải pháp đề xuất

Hệ thống **Cognitive Dynamic Spectrum Access (C-DSA)** sử dụng USRP làm nút cảm biến phổ tần, kết hợp **AI/ML nhẹ** chạy trên edge:

1. **Wideband Spectrum Sensing:** USRP quét liên tục băng tần 5G NR n78 (3.3–3.8 GHz), tạo spectrogram real-time, phát hiện spectrum holes (khoảng trống phổ tần)
2. **AI Spectrum Prediction:** Mô hình CNN-1D hoặc lightweight GRU dự đoán pattern sử dụng phổ tần trong 5–30 phút tới, cho phép lập lịch truyền dữ liệu IoT vào khung thời gian/kênh tối ưu
3. **Smart IoT Scheduler:** Dựa trên dự đoán AI, tự động điều phối ESP32 IoT nodes gửi dữ liệu cảm biến (nhiệt độ, độ ẩm đất, hình ảnh cây trồng) qua kênh có chất lượng tốt nhất
4. **Nông nghiệp Dashboard:** Web dashboard hiển thị dữ liệu canh tác + trạng thái phổ tần + khuyến nghị tưới/bón

**So sánh với 4G/Wi-Fi/NB-IoT:**

| Metric | Wi-Fi | NB-IoT | 4G LTE | **5G + C-DSA** |
|--------|:-----:|:------:|:------:|:--------------:|
| Device density | Thấp | Cao | TB | **Rất cao (mMTC)** |
| Throughput (hình ảnh) | TB | Rất thấp | TB | **Cao (eMBB)** |
| Dynamic spectrum | ❌ | ❌ | ❌ | **✅ AI-optimized** |
| Coverage nông thôn | Thấp | Cao | TB | **Cao + fallback** |

**Phương án dự phòng:** Khi không có 5G coverage → IoT nodes tự động chuyển sang LoRa/NB-IoT cho dữ liệu text, chỉ gửi hình ảnh khi có 5G. Dashboard hiển thị trạng thái kết nối hiện tại.

### Kiến trúc hệ thống

```mermaid
flowchart LR
    subgraph Field["🌾 Cánh đồng"]
        S1["ESP32 + DHT22\nNhiệt độ / Ẩm"]
        S2["ESP32 + Soil\nĐộ ẩm đất"]
        S3["ESP32-CAM\nHình ảnh cây trồng"]
    end
    
    subgraph Edge["💻 Edge Node — Thinkpad L14"]
        USRP["USRP B210\nSpectrum Sensing\n3.3-3.8 GHz"]
        AI["AI Model\nSpectrum Prediction\nONNX Runtime / CPU"]
        SCHED["Smart Scheduler\nChannel + Time Allocation"]
        DB["SQLite + TimescaleDB"]
    end
    
    subgraph App["🌐 Application"]
        DASH["Web Dashboard\nFastAPI + React"]
        ALERT["Khuyến nghị\nTưới / Bón / Cảnh báo"]
    end
    
    S1 & S2 & S3 -->|"WiFi / BLE"| SCHED
    USRP -->|"IQ Samples"| AI
    AI -->|"Optimal TX Windows"| SCHED
    SCHED --> DB
    DB --> DASH & ALERT
```

### Chi phí ước tính

| Hạng mục | Chi phí (VND) | Ghi chú |
|----------|-------------:|---------|
| USRP B210 | 0 | Mượn từ lab |
| ESP32 × 3 | 300,000 | ~100k/board |
| ESP32-CAM | 120,000 | Module camera |
| Cảm biến DHT22 + soil moisture | 200,000 | |
| Anten SMA 3.5 GHz | 150,000 | |
| GPU thuê (training AI) | 500,000 | 2-3 ngày Vast.ai |
| Linh tiện (dây, breadboard, nguồn) | 230,000 | |
| **Tổng** | **~1,500,000** | **~\$60 USD** |

### Tech Stack
- **GNU Radio + UHD** → điều khiển USRP, thu/phân tích IQ samples
- **Python + PyTorch** → training mô hình spectrum prediction
- **ONNX Runtime** → inference nhẹ trên CPU (Core Ultra 7 đủ mạnh)
- **ESP-IDF / Arduino** → firmware cảm biến IoT
- **FastAPI + React + Chart.js** → web dashboard
- **SQLite** → local database

### Điểm mạnh
- ✅ **Rất sáng tạo** — cognitive radio + AI spectrum prediction + nông nghiệp IoT = góc tiếp cận **cực kỳ khác biệt**, ít đội nào nghĩ đến
- ✅ **Chứng minh 5G role xuất sắc** — trực tiếp giải quyết bài toán phổ tần 5G, không chỉ "dùng 5G cho nhanh"
- ✅ **Demo mạnh & đáng tin** — USRP hiển thị waterfall spectrum live = trực quan, chắc chắn hoạt động
- ✅ **Chi phí cực thấp** — dưới 1.5 triệu VND
- ✅ **Tận dụng tối đa USRP** — đây là competitive advantage mà đa số đội không có
- ✅ **Vietnam-specific mạnh** — nông thôn VN + phổ tần 5G hạn chế = bài toán rất thực
- ✅ **Ethical & inclusive** — hướng đến nông dân, hòa nhập số

### Điểm yếu / Rủi ro
- ⚠️ Cần kiến thức DSP (xử lý tín hiệu số) và cognitive radio cơ bản
- ⚠️ AI model cần training data → phải thu thập spectrum data thật hoặc dùng synthetic + augmentation
- ⚠️ Giám khảo có thể hỏi: "Tại sao không để nhà mạng quản lý phổ tần?" → cần chuẩn bị argument về shared spectrum / CBRS model

---

## 💡 Ý tưởng 2: 5G URLLC Edge Health Monitor — Giám sát bệnh nhân nông thôn

> **Track 4: Nông thôn thông minh, hòa nhập số** (hoặc Track 5: Y tế)
> **5G Capabilities: URLLC + eMBB**

### Vấn đề thực tế tại Việt Nam
- Tỷ lệ tử vong bệnh tim mạch ~30% tổng tử vong tại VN
- Vùng nông thôn: khoảng cách đến bệnh viện tuyến trên có thể >50km
- Golden hour (nhồi máu cơ tim / đột quỵ) chỉ 60 phút, nhưng thời gian phát hiện + vận chuyển thường quá dài
- Trạm y tế xã thiếu thiết bị giám sát liên tục

**Người dùng:** Bệnh nhân mãn tính vùng nông thôn, trạm y tế xã, bác sĩ tuyến trên hỗ trợ từ xa.

### Giải pháp đề xuất

1. **Wearable ECG Gateway:** Module AD8232 + ESP32 thu tín hiệu ECG, truyền qua 5G edge
2. **Edge AI Arrhythmia Detector:** Mô hình ML nhẹ (1D-CNN) phát hiện bất thường nhịp tim <10ms inference
3. **5G Network Slicing Simulation:** Dùng USRP + srsRAN/Open5GS demo tách slice URLLC cho dữ liệu y tế, so sánh latency với slice eMBB
4. **Alert Pipeline:** Phát hiện bất thường → cảnh báo khẩn cấp đến bác sĩ + trạm y tế gần nhất

**So sánh 5G vs 4G/Wi-Fi:** URLLC cho latency <1ms (vs 4G ~50ms) — quan trọng cho real-time ECG monitoring và remote doctor consultation.

**Phương án dự phòng:** Khi mất 5G → gửi data qua 4G/NB-IoT với tần suất thấp hơn + alert SMS.

### Kiến trúc hệ thống

```mermaid
flowchart TD
    subgraph Patient["🏥 Bệnh nhân"]
        W["AD8232 + ESP32\nECG Wearable"]
    end
    
    subgraph FiveG["📡 5G Demo — USRP + srsRAN"]
        UE["UE Emulated"]
        GNB["gNB — USRP"]
        CORE["Open5GS Core\nNetwork Slicing"]
    end
    
    subgraph Edge["💻 Edge — Thinkpad L14"]
        AI["AI Arrhythmia\nDetector — 1D CNN"]
        RULE["Alert Engine"]
    end
    
    subgraph Response["🚑 Phản hồi"]
        DOC["Bác sĩ tuyến trên\nMobile App"]
        CLINIC["Trạm y tế xã\nDashboard"]
    end
    
    W -->|BLE| UE
    UE -->|URLLC Slice| GNB
    GNB --> CORE --> AI
    AI -->|Anomaly| RULE
    RULE --> DOC & CLINIC
```

### Chi phí ước tính

| Hạng mục | Chi phí (VND) | Ghi chú |
|----------|-------------:|---------|
| USRP B210 | 0 | Mượn |
| AD8232 ECG Module | 150,000 | |
| ESP32 | 100,000 | |
| Điện cực ECG | 50,000 | 10 miếng |
| GPU thuê | 500,000 | |
| Linh tiện | 200,000 | |
| **Tổng** | **~1,000,000** | **~\$40 USD** |

### Điểm mạnh
- ✅ **Impact xã hội rất cao** — y tế nông thôn, hòa nhập, bền vững → điểm tiêu chí #3 cao
- ✅ **Chi phí thấp nhất** trong 3 ý tưởng
- ✅ **Emotional appeal** — câu chuyện bệnh nhân nông thôn rất thuyết phục giám khảo

### Điểm yếu / Rủi ro
- ⚠️ **srsRAN + Open5GS rất phức tạp** — cần 2 USRP (1 UE, 1 gNB) hoặc dùng ZMQ virtual radio (giảm giá trị demo)
- ⚠️ **URLLC trên srsRAN hỗ trợ rất hạn chế** — phần lớn phải mô phỏng, không demo thật được
- ⚠️ **Nhiều đội sẽ chọn y tế** — cạnh tranh cao, khó nổi bật
- ⚠️ **Rủi ro demo cao** — nếu 5G stack crash trước giám khảo (chiếm 35% điểm vòng CK!) → thảm họa
- ⚠️ **Chứng minh 5G role khó** — giám khảo có thể hỏi: "4G latency 50ms đủ cho ECG monitoring rồi, tại sao cần URLLC?"

---

## 💡 Ý tưởng 3: 5G-V2X Cooperative Perception cho giao lộ thông minh

> **Track 3: Đô thị và giao thông thông minh**
> **5G Capabilities: URLLC + eMBB**

### Vấn đề thực tế tại Việt Nam
- ~30,000 vụ tai nạn giao thông/năm, phần lớn tại giao lộ
- Xe máy >70% phương tiện → traffic pattern hỗn loạn
- Camera giám sát hiện tại chỉ ghi hình, không phân tích real-time
- Hệ thống đèn giao thông cố định không thích ứng mật độ

**Người dùng:** Sở Giao thông Vận tải, cảnh sát giao thông, người tham gia giao thông.

### Giải pháp đề xuất

1. **Roadside Unit (RSU):** Camera IP + edge AI (YOLOv8-nano) phát hiện phương tiện, người đi bộ real-time
2. **5G V2X Communication:** USRP mô phỏng C-V2X sidelink (PC5), truyền Cooperative Awareness Message (CAM) và Decentralized Environmental Notification Message (DENM)
3. **Collision Warning:** Thuật toán trajectory prediction → cảnh báo va chạm <20ms
4. **Adaptive Traffic Signal:** Đề xuất điều chỉnh đèn tín hiệu dựa trên mật độ real-time

**So sánh 5G vs alternatives:** V2X cần latency cực thấp + reliability cao cho safety-critical messages mà Wi-Fi/4G không đảm bảo.

**Phương án dự phòng:** Khi không có 5G V2X → RSU camera vẫn hoạt động standalone với alert qua Wi-Fi/4G.

### Chi phí ước tính

| Hạng mục | Chi phí (VND) | Ghi chú |
|----------|-------------:|---------|
| USRP B210 | 0 | Mượn |
| Camera IP cũ × 2 | 600,000 | ~300k/camera |
| GPU thuê (YOLO) | 500,000 | |
| Linh tiện | 200,000 | |
| **Tổng** | **~1,300,000** | **~\$52 USD** |

### Điểm mạnh
- ✅ **Giao thông VN** là vấn đề ai cũng thấy → dễ gây đồng cảm
- ✅ **Demo visual** — video real-time detect phương tiện + bounding box rất impressive
- ✅ **V2X là trend toàn cầu** — phù hợp hướng phát triển công nghệ

### Điểm yếu / Rủi ro
- ⚠️ **C-V2X PC5 sidelink KHÔNG có open-source stack hoàn chỉnh cho USRP** — dealbreaker lớn nhất
- ⚠️ Phải tự implement V2X protocol hoặc chỉ simulate → giám khảo thấy phần 5G rỗng
- ⚠️ **YOLOv8 trên CPU laptop** có thể chậm → cần GPU hoặc optimize TensorRT
- ⚠️ **Nhiều đội chọn giao thông** — track phổ biến, khó nổi bật
- ⚠️ Cần 2 camera + setup phức tạp cho demo

---

## ⚔️ DEBATE: Phân tích theo 8 tiêu chí chính thức

### 1. Hiểu vấn đề thực tiễn & bối cảnh VN (V1: 15%)

| | Ý tưởng 1 — Spectrum IoT | Ý tưởng 2 — Health | Ý tưởng 3 — V2X |
|---|:---:|:---:|:---:|
| Điểm | **9/10** | 8/10 | 8/10 |

**Phân tích:** Ý tưởng 1 nêu được bài toán **rất cụ thể và ít ai nghĩ đến** — phổ tần 5G hạn chế ở nông thôn VN. Ý tưởng 2 & 3 dùng bài toán phổ biến (y tế nông thôn, tai nạn giao thông) — đúng nhưng không độc đáo.

### 2. Hiểu người dùng & bằng chứng xác thực (V1: 15%)

| | Ý tưởng 1 | Ý tưởng 2 | Ý tưởng 3 |
|---|:---:|:---:|:---:|
| Điểm | 8/10 | **9/10** | 7/10 |

**Phân tích:** Ý tưởng 2 thắng — bệnh nhân tim mạch nông thôn có data thống kê rõ ràng (30% tử vong). Ý tưởng 1 cần thêm phỏng vấn/khảo sát hợp tác xã để có bằng chứng. Ý tưởng 3 khó xác thực trực tiếp từ người dùng cuối (tài xế).

### 3. Tác động xã hội, hòa nhập & bền vững (V1: 15%)

| | Ý tưởng 1 | Ý tưởng 2 | Ý tưởng 3 |
|---|:---:|:---:|:---:|
| Điểm | 8.5/10 | **9/10** | 7/10 |

**Phân tích:** Y tế luôn có emotional impact mạnh nhất. Nông nghiệp hòa nhập số cho nông dân cũng tốt. Giao thông ít "inclusive" hơn.

### 4. Giải pháp kỹ thuật & sự phù hợp 5G (V1: 15%)

| | Ý tưởng 1 | Ý tưởng 2 | Ý tưởng 3 |
|---|:---:|:---:|:---:|
| Điểm | **9.5/10** | 7/10 | 6/10 |

> [!IMPORTANT]
> **Đây là tiêu chí phân biệt quyết định.** Cuộc thi yêu cầu *"chứng minh vai trò 5G"* và *"so sánh với 4G, Wi-Fi, NB-IoT."*

**Ý tưởng 1 thắng tuyệt đối:**
- Cognitive spectrum access **trực tiếp giải quyết bài toán ở tầng vật lý 5G** — không chỉ "dùng 5G cho nhanh"
- So sánh tự nhiên: Wi-Fi không có DSA, NB-IoT băng thông quá hẹp cho hình ảnh, 4G không có mMTC density
- USRP demo **sóng 5G thật** = chứng minh kỹ thuật thuyết phục nhất

**Ý tưởng 2:** Giám khảo sẽ hỏi "4G đủ cho ECG monitoring chưa?" — khó trả lời vì ECG data rate rất thấp (<10 kbps).

**Ý tưởng 3:** Không có C-V2X stack → phần 5G chỉ là mô phỏng → yếu.

### 5. Tính sáng tạo & nguyên bản (V1: 15%, V2: 15%, V3: 15%)

| | Ý tưởng 1 | Ý tưởng 2 | Ý tưởng 3 |
|---|:---:|:---:|:---:|
| Điểm | **9.5/10** | 6.5/10 | 7/10 |

**Ý tưởng 1:** Cognitive radio + AI prediction + nông nghiệp = **tổ hợp rất hiếm**. Hầu hết đội sẽ làm y tế hoặc giao thông.
**Ý tưởng 2 & 3:** Là ứng dụng kinh điển của 5G, nhiều paper/project đã có → khó claim "nguyên bản".

### 6. Đạo đức, an toàn & AI có trách nhiệm (V1: 10%)

| | Ý tưởng 1 | Ý tưởng 2 | Ý tưởng 3 |
|---|:---:|:---:|:---:|
| Điểm | 8/10 | 8/10 | 8/10 |

Ba ý tưởng tương đương — đều dùng AI, cần khai báo, giải thích được.

### 7. Kế hoạch phát triển, trình bày & phản biện (V1: 10%)

| | Ý tưởng 1 | Ý tưởng 2 | Ý tưởng 3 |
|---|:---:|:---:|:---:|
| Điểm | **9/10** | 7/10 | 6/10 |

**Ý tưởng 1:** Roadmap rõ ràng (30 ngày: thu spectrum data + train AI, 60 ngày: integrate IoT, 90 ngày: field test). Phản biện dễ defend vì cognitive radio là lĩnh vực nghiên cứu có cơ sở lý thuyết vững.
**Ý tưởng 2:** Roadmap phụ thuộc vào srsRAN hoạt động ổn định — rủi ro timeline.
**Ý tưởng 3:** Không có V2X stack → roadmap thiếu khả thi.

### 8. Demo/PoC (V1: 5%, V2: 25%, V3: 35% ← QUAN TRỌNG NHẤT Ở CHUNG KẾT!)

| | Ý tưởng 1 | Ý tưởng 2 | Ý tưởng 3 |
|---|:---:|:---:|:---:|
| Điểm | **9.5/10** | 6/10 | 5.5/10 |

> [!CAUTION]
> Demo chiếm **35% điểm vòng chung kết** — đây là tiêu chí nặng nhất. Chọn ý tưởng có demo **đáng tin cậy** là sống còn.

**Ý tưởng 1 — Demo flow:**
1. Bật USRP → waterfall spectrum hiện trên màn hình (sóng thật, rất visual) ✅
2. AI model highlight spectrum holes real-time ✅
3. ESP32 IoT nodes gửi data theo schedule AI → thành công rate hiển thị ✅
4. Dashboard hiển thị dữ liệu nông nghiệp + spectrum status ✅
5. So sánh before/after: throughput **có** vs **không có** DSA → con số cải thiện rõ ràng ✅

→ **Mỗi bước đều dùng công nghệ mature, xác suất hoạt động ~99%.**

**Ý tưởng 2:** srsRAN + Open5GS có thể crash live → 35% điểm bay. Dùng ZMQ thay USRP thì mất phần hardware ấn tượng.

**Ý tưởng 3:** Camera + YOLO demo được, nhưng phần V2X sidelink phải dùng video pre-recorded → giám khảo nhận ra ngay.

---

## 🏆 TỔNG KẾT XẾP HẠNG

### Điểm tổng hợp có trọng số (trung bình 3 vòng)

| Tiêu chí | Trọng số TB | Ý tưởng 1 | Ý tưởng 2 | Ý tưởng 3 |
|----------|:----------:|:---------:|:---------:|:---------:|
| Vấn đề VN | 10% | 9.0 | 8.0 | 8.0 |
| Người dùng | 10% | 8.0 | 9.0 | 7.0 |
| Tác động xã hội | 11.7% | 8.5 | 9.0 | 7.0 |
| Kỹ thuật & 5G | 13.3% | 9.5 | 7.0 | 6.0 |
| Sáng tạo | 15% | 9.5 | 6.5 | 7.0 |
| Đạo đức & AI | 6.7% | 8.0 | 8.0 | 8.0 |
| Trình bày | 11.7% | 9.0 | 7.0 | 6.0 |
| **Demo/PoC** | **21.7%** | **9.5** | **6.0** | **5.5** |
| **TỔNG (weighted)** | **100%** | **🥇 9.0** | **🥈 7.2** | **🥉 6.6** |

---

### 🥇 Nhất: AI-Powered Cognitive Spectrum Access cho Nông nghiệp IoT

> **Điểm: 9.0/10** · Track: Nông thôn thông minh · Chi phí: ~1.5 triệu VND
>
> **Lý do chọn:**
> 1. **Sáng tạo nhất** — cognitive radio + AI + IoT nông nghiệp là tổ hợp cực hiếm trong cuộc thi sinh viên
> 2. **Demo đáng tin nhất** — GNU Radio + USRP là combo đã được kiểm chứng hàng chục năm, waterfall spectrum live = "wow factor" trước giám khảo
> 3. **Chứng minh 5G role tốt nhất** — giải quyết bài toán ở tầng vật lý 5G, không phải chỉ "dùng 5G cho nhanh hơn"
> 4. **Rủi ro thấp nhất** — mỗi component đều có mature toolchain, không phụ thuộc experimental software
> 5. **Tận dụng tối đa USRP** — đây là competitive advantage mà đa số đội không có
> 6. **Chi phí kinh tế nhất** so với giá trị demo

### 🥈 Nhì: 5G URLLC Edge Health Monitor

> **Điểm: 7.2/10** · Track: Nông thôn / Y tế · Chi phí: ~1 triệu VND
>
> **Lý do xếp nhì:** Impact xã hội mạnh nhất nhưng **rủi ro kỹ thuật quá cao**. srsRAN/Open5GS là con dao hai lưỡi — nếu hoạt động thì demo ấn tượng, nếu crash trước giám khảo (Demo chiếm 35% vòng CK) thì mất tất cả. Ngoài ra, nhiều đội sẽ chọn y tế → khó nổi bật về sáng tạo. **Chỉ nên chọn nếu team đã có kinh nghiệm với srsRAN.**

### 🥉 Ba: 5G-V2X Cooperative Perception

> **Điểm: 6.6/10** · Track: Đô thị & giao thông · Chi phí: ~1.3 triệu VND
>
> **Lý do xếp ba:** Ý tưởng hay nhưng **không có open-source C-V2X stack** cho USRP là dealbreaker nghiêm trọng. Phần V2X phải mô phỏng → giám khảo thấy phần 5G thiếu thực chất. Camera + YOLO thì nhiều đội làm được mà không cần 5G. **Chỉ nên chọn nếu team sẵn sàng implement V2X protocol từ đầu** (ước tính >200 giờ).

---

## 🎯 Hành động tiếp theo nếu chọn Ý tưởng 1

> [!TIP]
> **Kế hoạch 30-60-90 ngày:**
> - **Tuần 1-2 (trước 15/12):** Viết bản thuyết minh 5 trang, nộp vòng sơ loại
> - **30 ngày:** Setup USRP + GNU Radio, thu thập spectrum data tại band n78, train AI model v1
> - **60 ngày:** Tích hợp ESP32 IoT nodes, build smart scheduler, test end-to-end
> - **90 ngày:** Build dashboard, đo benchmark before/after DSA, chuẩn bị slide + video demo 2-3 phút
>
> **Mẹo tăng điểm:**
> - Thêm slide so sánh throughput "có DSA" vs "không có DSA" → cải thiện X% → con số thuyết phục
> - Nhấn mạnh "CBRS-like model cho Việt Nam" — tham chiếu FCC CBRS framework của Mỹ → nâng tầm học thuật
> - Chuẩn bị câu trả lời: "Khác gì spectrum management của nhà mạng?" → "Chúng tôi giải quyết ở tầng edge/user, bổ sung cho nhà mạng, giống CBRS tier 3"
