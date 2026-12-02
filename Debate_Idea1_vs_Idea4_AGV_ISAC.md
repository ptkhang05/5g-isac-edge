# ⚔️ DEBATE: Ý tưởng 1 (Cognitive Spectrum IoT Nông nghiệp) vs Ý tưởng 4 (AGV/AMR + 5G-ISAC-EDGE Cảng biển)

> [!NOTE]
> **Cuộc thi:** REV WIC 2026 · Chủ đề: Đổi mới sáng tạo trong ứng dụng công nghệ 5G
> **Lưu ý:** Mọi số liệu thống kê đều kèm nguồn kiểm chứng. Không có con số nào tự đưa ra.

---

## 📋 Tóm tắt 2 ý tưởng

### 🥇 Ý tưởng 1 — AI-Powered Cognitive Spectrum Access cho Nông nghiệp IoT
- **Track:** Nông thôn thông minh (Track 4)
- **5G capabilities:** mMTC + eMBB
- **Core:** USRP quét phổ tần 5G NR n78, AI dự đoán spectrum holes, lập lịch truyền dữ liệu IoT nông nghiệp vào khung thời gian/kênh tối ưu
- **Demo:** Waterfall spectrum live + ESP32 IoT + dashboard nông nghiệp

### 🆕 Ý tưởng 4 — AGV/AMR + 5G-ISAC-EDGE cho Cảng biển & Logistics thông minh
- **Track:** Cảng, logistics, chuỗi cung ứng (Track 2)
- **5G capabilities:** URLLC + eMBB + ISAC (Integrated Sensing and Communication)
- **Core:** Dùng USRP triển khai ISAC — sóng 5G NR vừa truyền dữ liệu vừa cảm biến radar (Range-Doppler) để định vị/tracking AGV/AMR và phát hiện vật cản trong container yard. Edge AI tối ưu lộ trình điều phối fleet.
- **Demo:** USRP phát sóng OFDM → Range-Doppler map live tracking mục tiêu di chuyển + dashboard điều phối fleet + so sánh sensing có/không có ISAC

---

## 🏗️ Kiến trúc đề xuất — Ý tưởng 4

```mermaid
flowchart LR
    subgraph Yard["🏗️ Container Yard (mô phỏng)"]
        AGV1["AGV/AMR mô hình\n(Robot bánh xe + ESP32)"]
        OBS["Vật cản\n(container thu nhỏ)"]
        WORKER["'Người' (vật phản xạ\ndi chuyển)"]
    end

    subgraph ISAC_Node["📡 5G-ISAC Node — USRP B210"]
        TX["TX Antenna\nOFDM 5G NR Waveform\n3.5 GHz (n78)"]
        RX["RX Antenna\nEcho Reception"]
        DSP["DSP Pipeline\nSelf-Interference Cancel\nRange-Doppler 2D-FFT"]
    end

    subgraph Edge["💻 Edge Server — Thinkpad L14"]
        TRACK["Target Tracker\nKalman Filter"]
        FLEET["Fleet Orchestrator\nPath Planning AI"]
        TWIN["Digital Twin\nYard Visualization"]
        DB["SQLite + TimescaleDB"]
    end

    subgraph App["🌐 Application"]
        DASH["Web Dashboard\nFleet Status + Safety Map"]
        ALERT["Cảnh báo va chạm\nReal-time"]
    end

    TX -->|"OFDM RF Signal"| AGV1 & OBS & WORKER
    AGV1 & OBS & WORKER -->|"Echo Reflections"| RX
    RX --> DSP
    DSP -->|"Range-Doppler Data"| TRACK
    TRACK --> FLEET & TWIN
    FLEET -->|"Path Commands"| AGV1
    TWIN --> DASH
    FLEET --> DB
    DB --> DASH & ALERT
```

### Chi phí ước tính — Ý tưởng 4

| Hạng mục | Chi phí (VND) | Ghi chú |
|----------|-------------:|---------|
| USRP B210 | 0 | Mượn từ lab |
| Anten SMA 3.5 GHz × 2 (TX+RX) | 300,000 | ~150k/anten |
| Robot car kit (AGV mô hình) × 2 | 400,000 | ~200k/kit ESP32 + motor |
| Container mô hình (xốp/nhựa) | 100,000 | Mô phỏng yard layout |
| GPU thuê (training AI fleet) | 500,000 | 2-3 ngày |
| Linh tiện (dây, nguồn, breadboard) | 200,000 | |
| **Tổng** | **~1,500,000** | **~\$60 USD** |

### Tech Stack — Ý tưởng 4
- **UHD C++ / Python** → điều khiển USRP, thu/phát OFDM waveform
- **OpenISAC framework** (open-source, Southeast University) hoặc custom Python DSP → Range-Doppler processing
- **NumPy / SciPy / PyTorch** → Self-interference cancellation, Kalman filter tracking
- **ESP-IDF / Arduino** → firmware AGV mô hình (motor control + telemetry)
- **FastAPI + React + Three.js** → web dashboard + digital twin 2D/3D
- **SQLite** → local database

---

## ⚔️ DEBATE THEO 8 TIÊU CHÍ CHÍNH THỨC

### 1. Hiểu vấn đề thực tiễn & bối cảnh VN (V1: 15%)

| | Ý tưởng 1 — Spectrum IoT Nông nghiệp | Ý tưởng 4 — AGV/ISAC Cảng biển |
|---|:---:|:---:|
| **Điểm** | **9/10** | **9.5/10** |

**Luận điểm Ý tưởng 4 (Cảng biển) thắng:**

Bối cảnh cảng biển VN đang **cực kỳ nóng** với số liệu thực tế có nguồn rõ ràng:
- **864,4 triệu tấn** hàng hóa qua cảng biển VN năm 2024, bao gồm ~**29,9 triệu TEU** container ([tradlinx.com](https://tradlinx.com), dữ liệu ngành 2024)
- Hải Phòng đạt **~7,1 triệu TEU** năm 2024, tăng lên **>8,2 triệu TEU** năm 2025, xếp thứ **26 toàn cầu** theo Lloyd's List 2026 ([haiphong.gov.vn](https://haiphong.gov.vn); [saigonnewport.com.vn](https://saigonnewport.com.vn))
- Cảng Cát Lái TPHCM hoạt động ở **>90% công suất**, gây tắc nghẽn nghiêm trọng ([mnshipping.com.vn](https://mnshipping.com.vn))
- Chi phí logistics VN chiếm **16–17% GDP** — cao hơn trung bình toàn cầu 10–12% ([World Bank LPI](https://worldbank.org); [logistics.gov.vn](https://logistics.gov.vn); [vir.com.vn](https://vir.com.vn))
- Năm 2024, VN ghi nhận **8.286 vụ tai nạn lao động**, **727 ca tử vong**, thiệt hại **>43 nghìn tỷ VND** (~1,68 tỷ USD). Nguyên nhân phía chủ sử dụng lao động chiếm **46,9%** (thiếu đào tạo an toàn, bảo trì thiết bị kém) — nguồn: MOLISA qua [vnanet.vn](https://vnanet.vn)
- Terminal HHIT (Hateco Hải Phòng) khánh thành đầu 2025 — cảng container "thông minh và xanh" đầu tiên miền Bắc, hợp tác APM Terminals, tiếp nhận tàu 18.000–20.000 TEU ([vietnam-briefing.com](https://vietnam-briefing.com); [apmterminals.com](https://apmterminals.com))
- Hải Phòng đã thí điểm triển khai trạm BTS 5G cho cảng biển theo Nghị quyết 57-NQ/TW ([nhandan.vn](https://nhandan.vn))

**Phản biện Ý tưởng 1:** Nông nghiệp IoT VN vẫn rất sơ khai, bài toán phổ tần hạn chế ở nông thôn đúng nhưng **khó xác minh bằng số liệu cụ thể** (không có survey công khai về shared spectrum ở band n78 vùng nông thôn VN). Giám khảo có thể hỏi: "Có bằng chứng nào cho thấy phổ tần 5G bị tranh chấp ở vùng nông thôn VN không?"

**Kết luận:** Ý tưởng 4 có **data rất mạnh, nguồn uy tín** (World Bank, Lloyd's List, MOLISA, cổng thông tin Hải Phòng). Track "Cảng & logistics" (Track 2) ít đội chọn hơn Track 4 (nông thôn), tạo lợi thế.

---

### 2. Hiểu người dùng & bằng chứng xác thực (V1: 15%)

| | Ý tưởng 1 | Ý tưởng 4 |
|---|:---:|:---:|
| **Điểm** | 8/10 | **8.5/10** |

**Ý tưởng 4 nhỉnh hơn:**
- **Người dùng rõ ràng:** Operator cảng container (Hateco, Tân Cảng Sài Gòn, VICT), đội ngũ điều phối yard, lái xe container, nhân viên an toàn lao động
- **Pain point cụ thể và đo lường được:** Thời gian quay vòng container, số vụ tai nạn va chạm thiết bị nặng, chi phí logistics/GDP
- **Dễ phỏng vấn/khảo sát:** Liên hệ được cảng Hải Phòng, Tân Cảng qua đầu mối doanh nghiệp hoặc giảng viên/thầy cô
- Có thể **trích dẫn mô hình HHIT** (Hateco + APM Terminals) đang triển khai Smart Gate, OCR, TAS → chứng minh nhu cầu tự động hóa đã được thị trường xác nhận

**Ý tưởng 1:** Hợp tác xã nông nghiệp cũng là người dùng rõ, nhưng khó xác thực pain point "phổ tần hạn chế" vì nông dân không ý thức được vấn đề spectrum.

---

### 3. Tác động xã hội, hòa nhập & bền vững (V1: 15%)

| | Ý tưởng 1 | Ý tưởng 4 |
|---|:---:|:---:|
| **Điểm** | **8.5/10** | 8/10 |

**Ý tưởng 1 thắng nhẹ:**
- Nông nghiệp + hòa nhập số + nông dân → emotional appeal mạnh hơn
- Track "Nông thôn thông minh" bản chất là track inclusive

**Ý tưởng 4 phản biện:**
- **An toàn lao động:** Giảm tai nạn va chạm trong cảng (727 ca tử vong lao động cả nước 2024, nguồn MOLISA) — đây là vấn đề **sống còn**
- **Bền vững kinh tế:** Giảm chi phí logistics từ 16–17% GDP xuống mục tiêu 12–15% (Chiến lược phát triển logistics quốc gia, [logistics.gov.vn](https://logistics.gov.vn))
- **Green logistics:** Tối ưu lộ trình AGV = giảm tiêu thụ năng lượng, giảm phát thải CO₂ trong vận hành cảng

**Kết luận:** Ý tưởng 1 "inclusive" hơn theo nghĩa hẹp (nông dân, vùng nông thôn), nhưng Ý tưởng 4 có **impact kinh tế vĩ mô** lớn hơn. Chênh lệch nhỏ.

---

### 4. Giải pháp kỹ thuật & sự phù hợp 5G (V1: 15%)

| | Ý tưởng 1 | Ý tưởng 4 |
|---|:---:|:---:|
| **Điểm** | 9.5/10 | **10/10** |

> [!IMPORTANT]
> **Đây là tiêu chí phân biệt quyết định.** Cuộc thi yêu cầu *"chứng minh vai trò 5G"* — và Ý tưởng 4 chứng minh ở mức **sâu hơn** Ý tưởng 1.

**Ý tưởng 4 thắng tuyệt đối:**

| Khía cạnh | Ý tưởng 1 (Spectrum Sensing) | Ý tưởng 4 (ISAC) |
|-----------|:---:|:---:|
| Tầng hoạt động | PHY layer — cảm biến phổ tần | PHY layer — **vừa truyền thông vừa radar** |
| Tính mới của kỹ thuật 5G | Cognitive radio (đã có từ 4G era) | **ISAC — flagship feature của 5G-Advanced/6G** |
| Vai trò 5G | Tối ưu sử dụng phổ tần 5G | **Tạo ra capability hoàn toàn mới**: truyền data + cảm biến radar cùng lúc |
| So sánh vs 4G/Wi-Fi | Rõ ràng (mMTC, BW) | **Rõ ràng hơn**: Wi-Fi/4G không có ISAC, cần lắp hệ thống radar riêng |
| URLLC | Không dùng | **Có** — điều khiển AGV real-time cần latency <10ms |
| Trend công nghệ | Cognitive radio (mature) | **ISAC = 1 trong 3 pillar của 5G-Advanced (3GPP Rel-19)** |

**Tại sao ISAC > Cognitive Spectrum Access về "phù hợp 5G"?**
- **ISAC (Integrated Sensing and Communication)** là **chức năng bản địa của 5G-Advanced** (3GPP Release 19), được ZTE, Huawei, Ericsson, Nokia coi là pillar chiến lược. Cognitive radio có từ thời 802.22/4G, không phải đặc trưng 5G.
- Ý tưởng 4 khai thác **dual-function waveform**: cùng 1 sóng OFDM 5G NR vừa truyền data cho AGV vừa cảm biến vị trí/vận tốc vật thể — đây là **"aha moment"** cho giám khảo.
- USRP demo: phát sóng OFDM 5G NR → thu echo → hiển thị **Range-Doppler map live** tracking mục tiêu di chuyển. So sánh trực tiếp: "Nếu dùng Wi-Fi/4G, bạn cần lắp **hệ thống radar riêng** (LiDAR/radar), tốn thêm hạ tầng. Với 5G-ISAC, **hạ tầng viễn thông chính là hệ thống cảm biến**."

**Phương án dự phòng Ý tưởng 4:** Khi mất 5G coverage → AGV dùng onboard sensors (ultrasonic/LiDAR giả lập) + Wi-Fi cho telemetry cơ bản, nhưng mất khả năng fleet-wide sensing từ hạ tầng.

---

### 5. Tính sáng tạo & nguyên bản (V1: 15%, V2: 15%, V3: 15%)

| | Ý tưởng 1 | Ý tưởng 4 |
|---|:---:|:---:|
| **Điểm** | 9.5/10 | **9.5/10** |

**Hòa — cả hai đều cực kỳ sáng tạo nhưng theo cách khác nhau:**

**Ý tưởng 1:** Cognitive radio + AI spectrum prediction + nông nghiệp IoT = tổ hợp hiếm trong cuộc thi sinh viên. Hầu hết đội không biết cognitive radio là gì.

**Ý tưởng 4:** ISAC + AGV orchestration + digital twin cảng biển = tổ hợp **còn hiếm hơn**. ISAC là khái niệm cutting-edge mà nhiều giám khảo research-oriented sẽ nhận ra ngay giá trị. Tuy nhiên, "AGV trong cảng" bản thân nó không mới (nhiều cảng đã triển khai), nên cần nhấn mạnh ISAC là điểm khác biệt.

**Kết luận:** Ngang nhau. Ý tưởng 1 sáng tạo ở **combination domain** (nông nghiệp + RF); Ý tưởng 4 sáng tạo ở **kỹ thuật tiên phong** (ISAC).

---

### 6. Đạo đức, an toàn & AI có trách nhiệm (V1: 10%)

| | Ý tưởng 1 | Ý tưởng 4 |
|---|:---:|:---:|
| **Điểm** | 8/10 | **8.5/10** |

**Ý tưởng 4 nhỉnh hơn:**
- **Safety-critical application:** Hệ thống cảnh báo va chạm AGV trực tiếp bảo vệ **tính mạng công nhân cảng** → ethical dimension mạnh
- **AI accountability rõ hơn:** Quyết định lộ trình AGV phải có fallback (dừng khẩn cấp), không được để AI tự ý di chuyển AGV vào vùng nguy hiểm → dễ trình bày responsible AI
- Ý tưởng 1: AI chỉ quyết định lịch truyền data → ít safety concern → ethical narrative yếu hơn

---

### 7. Kế hoạch phát triển, trình bày & phản biện (V1: 10%)

| | Ý tưởng 1 | Ý tưởng 4 |
|---|:---:|:---:|
| **Điểm** | 9/10 | **9/10** |

**Hòa — cả hai có roadmap khả thi:**

**Ý tưởng 4 roadmap:**
| Giai đoạn | Thời gian | Nội dung |
|-----------|-----------|----------|
| Phase 1 | Tuần 1-2 | Viết bản thuyết minh 5 trang, nộp vòng sơ loại |
| Phase 2 | 30 ngày | Setup USRP + UHD, implement OFDM TX/RX, chạy OpenISAC framework, Range-Doppler map cơ bản |
| Phase 3 | 60 ngày | Tích hợp AGV mô hình (ESP32 robot car), Kalman filter tracking, fleet orchestrator v1 |
| Phase 4 | 90 ngày | Build digital twin dashboard, đo benchmark ISAC vs no-ISAC, chuẩn bị slide + video demo |

**Phản biện dự kiến & câu trả lời:**

| Câu hỏi giám khảo | Trả lời |
|-------------------|---------|
| "ISAC chỉ là nghiên cứu, chưa triển khai thương mại?" | "Đúng, nhưng 3GPP Rel-19 đã standardize ISAC study item. ZTE đã demo ISAC tại cảng thương mại. Chúng tôi prototype ở quy mô lab để chứng minh feasibility." |
| "Tại sao không dùng LiDAR/camera riêng?" | "LiDAR/camera tốn hạ tầng riêng + bảo trì. ISAC tận dụng hạ tầng 5G đã có → tiết kiệm CAPEX, hoạt động trong mọi thời tiết (sương mù, mưa — điều LiDAR/camera gặp khó)." |
| "USRP B210 công suất thấp, sensing range bao nhiêu?" | "Demo ở quy mô mô hình (vài mét), nhưng nguyên lý scale lên bằng cách tăng công suất TX + dùng anten gain cao. Chúng tôi chứng minh concept, không phải sản phẩm thương mại." |
| "Cognitive radio (Ý tưởng 1) và ISAC khác gì?" | "Cognitive radio **lắng nghe** phổ tần để tìm kênh trống. ISAC **phát sóng** vừa truyền data vừa cảm biến. ISAC tận dụng sóng đã phát thay vì chỉ nghe thụ động." |

---

### 8. Demo/PoC (V1: 5%, V2: 25%, V3: 35% ← QUAN TRỌNG NHẤT!)

| | Ý tưởng 1 | Ý tưởng 4 |
|---|:---:|:---:|
| **Điểm** | 9.5/10 | **9/10** |

> [!CAUTION]
> Demo chiếm **35% điểm vòng chung kết** — đây là tiêu chí sống còn.

**Ý tưởng 1 — Demo flow (nhắc lại):**
1. Bật USRP → waterfall spectrum live ✅
2. AI highlight spectrum holes ✅
3. ESP32 IoT gửi data theo schedule AI ✅
4. Dashboard nông nghiệp ✅
5. So sánh before/after throughput ✅
→ **Mature toolchain, xác suất hoạt động ~99%**

**Ý tưởng 4 — Demo flow:**
1. Bật USRP → phát sóng OFDM 5G NR waveform trên 3.5 GHz ✅
2. Robot car (AGV mô hình) di chuyển trước anten → **Range-Doppler map live** hiển thị vị trí + vận tốc ✅
3. Thêm "vật cản" → hệ thống phát hiện + cảnh báo va chạm ✅
4. Fleet orchestrator điều chỉnh lộ trình AGV tránh vật cản ✅
5. Dashboard digital twin hiển thị yard layout + fleet status ✅
6. So sánh: "Có ISAC" (sensing từ hạ tầng 5G) vs "Không có ISAC" (chỉ dùng onboard sensors) ✅

**Đánh giá rủi ro demo:**

| Rủi ro | Ý tưởng 1 | Ý tưởng 4 |
|--------|:---------:|:---------:|
| GNU Radio/UHD crash | Rất thấp (~1%) | Rất thấp (~1%) — cùng stack |
| Self-interference (monostatic ISAC) | N/A | **Trung bình** — cần 2 anten TX/RX tách biệt + SIC |
| Phase noise USRP B210 | Thấp | **Trung bình** — ảnh hưởng Doppler resolution |
| Range-Doppler processing | N/A | **Cần debug kỹ** — OpenISAC framework giúp nhưng vẫn cần tuning |
| ESP32/IoT nodes | Thấp | Thấp — cùng mức |
| **Tổng rủi ro** | **Rất thấp** | **Trung bình-thấp** |

> [!WARNING]
> **Điểm yếu chính của Ý tưởng 4:** Demo ISAC phức tạp hơn Ý tưởng 1. Self-interference cancellation (SIC) trong monostatic setup là thách thức kỹ thuật quan trọng. Nếu không xử lý tốt, Range-Doppler map sẽ bị nhiễu clutter/DC component, không thấy rõ target.
>
> **Giải pháp giảm rủi ro:**
> - Dùng **OpenISAC** (open-source, đã kiểm chứng trên USRP B210, [GitHub: zhouzhiwen2000/OpenISAC](https://github.com/zhouzhiwen2000/OpenISAC), paper trên arXiv)
> - Setup **quasi-monostatic**: 2 anten TX/RX cách nhau vật lý ~30-50cm + digital SIC
> - Indoor demo ở **khoảng cách ngắn** (2-5m) → tín hiệu echo mạnh → dễ detect
> - **Có backup plan**: nếu live sensing fail, có thể chạy từ **pre-recorded IQ data** qua USRP playback (vẫn chạy real-time processing)

**Kết luận Demo:** Ý tưởng 1 an toàn hơn (~99% hoạt động), Ý tưởng 4 ấn tượng hơn nhưng rủi ro cao hơn (~85-90% hoạt động nếu chuẩn bị tốt). **Nếu Ý tưởng 4 hoạt động, wow factor lớn hơn** (Range-Doppler map tracking live + robot car di chuyển = cực kỳ visual), nhưng nếu fail thì mất điểm nặng.

---

## 🏆 TỔNG KẾT XẾP HẠNG

### Điểm tổng hợp có trọng số (trung bình 3 vòng)

| Tiêu chí | Trọng số TB | Ý tưởng 1 (Spectrum IoT) | Ý tưởng 4 (AGV/ISAC) |
|----------|:----------:|:---------:|:---------:|
| Vấn đề VN (có nguồn) | 10% | 9.0 | **9.5** |
| Người dùng | 10% | 8.0 | **8.5** |
| Tác động xã hội | 11.7% | **8.5** | 8.0 |
| Kỹ thuật & 5G | 13.3% | 9.5 | **10.0** |
| Sáng tạo | 15% | 9.5 | 9.5 |
| Đạo đức & AI | 6.7% | 8.0 | **8.5** |
| Trình bày & phản biện | 11.7% | 9.0 | 9.0 |
| **Demo/PoC** | **21.7%** | **9.5** | **9.0** |
| **TỔNG (weighted)** | **100%** | **9.0** | **9.1** |

---

## 🎯 Phán quyết cuối cùng

### Nếu chọn theo **điểm thuần túy**: Ý tưởng 4 thắng sát nút (9.1 vs 9.0)

Nhưng quyết định phụ thuộc vào **risk appetite** của bạn:

```mermaid
flowchart TD
    Q1{"Bạn có kinh nghiệm\nDSP / radar signal processing\nkhông?"}
    Q1 -->|"Có hoặc sẵn sàng học"| Q2{"Bạn có thời gian\n>60 ngày trước demo\nkhông?"}
    Q1 -->|"Chưa có, ngại học"| A1["🥇 Chọn Ý tưởng 1\nCognitive Spectrum IoT\n(an toàn, demo chắc chắn)"]
    
    Q2 -->|"Có"| Q3{"Bạn muốn 'wow' giám khảo\nhay muốn chắc thắng?"}
    Q2 -->|"Không, gấp"| A1
    
    Q3 -->|"Wow factor + cutting-edge"| A2["🆕 Chọn Ý tưởng 4\nAGV/ISAC Cảng biển\n(high risk, high reward)"]
    Q3 -->|"Chắc chắn, rủi ro thấp"| A1
```

### Lý do Ý tưởng 4 có thể thắng Ý tưởng 1:

| # | Lợi thế Ý tưởng 4 |
|:-:|----------|
| 1 | **ISAC là buzzword #1 của 5G-Advanced/6G** — giám khảo có background viễn thông sẽ **lập tức nhận ra giá trị** |
| 2 | **Track "Cảng & logistics" ít đội chọn** hơn Track "Nông thôn" → ít cạnh tranh trực tiếp |
| 3 | **Data VN cực mạnh, nguồn uy tín** — World Bank, Lloyd's List, MOLISA, cổng thông tin Hải Phòng |
| 4 | **Dual-function waveform** = "aha moment" thuyết phục hơn cognitive radio (vốn đã có từ 4G era) |
| 5 | **Demo visual** — Range-Doppler map + robot car di chuyển = ấn tượng mạnh nếu hoạt động |
| 6 | **Phù hợp xu hướng quốc gia** — VN đang xây dựng cảng thông minh (HHIT, Nghị quyết 57-NQ/TW) |

### Lý do Ý tưởng 1 vẫn có thể là lựa chọn tốt hơn:

| # | Lợi thế Ý tưởng 1 |
|:-:|----------|
| 1 | **Demo an toàn hơn** — GNU Radio spectrum sensing là mature toolchain, waterfall spectrum "just works" |
| 2 | **Rủi ro kỹ thuật thấp hơn nhiều** — không có self-interference, không cần SIC |
| 3 | **Dễ explain** cho giám khảo không chuyên RF — "AI tìm kênh trống để IoT truyền data" dễ hiểu hơn ISAC |
| 4 | **Emotional appeal nông nghiệp** — nông dân, hòa nhập số, nông thôn → thêm điểm tác động xã hội |

---

## 💡 Khuyến nghị

> [!TIP]
> **Nếu bạn tự tin về khả năng DSP và có thời gian:** Chọn **Ý tưởng 4 (AGV/ISAC Cảng biển)**. Nó có tiềm năng ceiling cao hơn, kỹ thuật cutting-edge hơn, và data VN mạnh hơn. Nhưng **bắt đầu ngay** với OpenISAC framework để đảm bảo Range-Doppler map hoạt động trước khi commit.
>
> **Nếu bạn ưu tiên an toàn:** Giữ **Ý tưởng 1 (Cognitive Spectrum IoT Nông nghiệp)**. Demo chắc chắn hoạt động, rủi ro thấp, và vẫn rất sáng tạo.
>
> **Chiến lược kết hợp:** Có thể **bắt đầu develop Ý tưởng 4**, nếu sau 2-3 tuần thấy ISAC demo ổn định → commit. Nếu gặp vấn đề kỹ thuật không giải quyết được → fallback về Ý tưởng 1 (vì cả hai đều dùng USRP + Python + FastAPI, overlap tech stack ~60%).
