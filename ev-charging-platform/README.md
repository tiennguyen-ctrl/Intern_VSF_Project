# Nền tảng quản lý trạm sạc xe điện thông minh

> **Trạng thái hiện tại:** thư mục này mới có README và tài liệu mindmap, **chưa có mã nguồn**. Mọi phần kỹ thuật dưới đây là thiết kế/dự kiến, đánh dấu **[TODO]** nếu chưa làm.

## 1. Bối cảnh và mục tiêu

Backend điều phối mạng trạm sạc xe điện: nhận dữ liệu từ trụ sạc qua OCPP, cho người dùng đặt chỗ, thanh toán bằng ví điện tử, giá động theo nhu cầu, và AI dự báo nhu cầu sạc (lập lịch và cân bằng tải là phần làm thêm). Bối cảnh ứng dụng: hệ sinh thái Vingroup (V-GREEN, VinFast).

Mục tiêu:

1. Kết nối và giám sát trụ sạc theo chuẩn OCPP (dùng trình giả lập, không cần phần cứng).
2. Đặt chỗ trước, không đặt trùng khi nhiều người đặt đồng thời (khóa phân tán Redis, timeout giữ chỗ).
3. Ví điện tử với sổ cái kế toán kép, giao dịch idempotent, Saga cho luồng "đặt chỗ + thanh toán", Outbox pattern.
4. Giá động theo khung giờ và nhu cầu, có giá trần và giá sàn.
5. AI: dự báo nhu cầu theo trạm và giờ (so với baseline trung bình theo giờ, đo bằng MAPE/RMSE); nếu còn thời gian, lập lịch sạc trong giới hạn công suất trạm (làm thêm).

### Vấn đề cần giải quyết

> **Giả định, chưa kiểm chứng:** các pain point dưới đây được suy ra từ tính năng. Cột "Nguồn" chỉ dùng bài báo và diễn đàn ở Việt Nam, là phản ánh của người dùng chứ chưa phải khảo sát có phương pháp. **[TODO]** mở bài gốc kiểm lại nội dung và bổ sung nguồn cho các dòng còn trống.

**Người dùng xe điện**

| Pain point (giả định) | Tính năng giải quyết | Nguồn |
|---|---|---|
| Đến trạm thì hết cổng sạc, phải chờ | Đặt chỗ trước, tìm trạm và cổng trống | [VietNamNet](https://vietnamnet.vn/xe-xang-hang-quan-chiem-cho-tram-sac-xe-dien-ha-noi-2169566.html): giờ cao điểm trạm kín xe, chờ đến khi sạc đầy khoảng 2,5 giờ; [diễn đàn VinFast](https://vinfast.vn/dien-dan/thao-luan/qua-tai-tram-sac-tai-ha-noi-con-qua-nhieu-tram-chua-kich-hoat-va-qua-it-diem-sac-khong-tinh-phi-gui-xe/): phản ánh quá tải ở Hà Nội. **[TODO]** kiểm lại bài gốc |
| Có người đặt trùng hoặc chiếm chỗ đã đặt | Khóa Redis chống trùng, timeout giữ chỗ, hủy và no-show | [VnExpress](https://vnexpress.net/nhung-kieu-chiem-cho-sac-xe-dien-cua-tai-xe-viet-4784719.html), [Thanh Niên](https://thanhnien.vn/cuoc-chien-gianh-cho-do-xe-tai-tram-sac-o-to-dien-vinfast-1851496847.htm), [Tiền Phong](https://tienphong.vn/nguoi-dung-xe-dien-buc-xuc-vi-bi-chiem-cho-sac-post1438533.tpo): xe xăng, xe đã sạc đầy chiếm chỗ. **[TODO]** kiểm lại bài gốc |
| Trạm có nhưng không đúng loại đầu sạc hoặc công suất xe | Lọc trạm theo thông tin xe (nhánh 9) | [TODO] chưa có nguồn ở Việt Nam |
| Không biết giá trước khi sạc | Minh bạch giá: hiển thị giá trước khi đặt | [Thương Trường](https://thuongtruong.com.vn/news/gia-sac-xe-dien-can-minh-bach-tung-khoan-de-nguoi-dung-de-so-sanh-170445.html), [Xehay](https://xehay.vn/sac-xe-dien-tai-viet-nam-gia-cao-chua-dong-bo.html): giá không đồng nhất, cần minh bạch từng khoản. **[TODO]** kiểm lại bài gốc |
| Thanh toán rườm rà, sợ trừ tiền sai hoặc trừ hai lần | Ví điện tử, sổ cái kép, idempotency, Saga | [TODO] chưa có nguồn ở Việt Nam |

**Nhà vận hành mạng trạm**

| Pain point (giả định) | Tính năng giải quyết | Nguồn |
|---|---|---|
| Giờ cao điểm quá tải, giờ thấp điểm bỏ trống | Giá động, dự báo nhu cầu | [VietNamNet](https://vietnamnet.vn/xe-xang-hang-quan-chiem-cho-tram-sac-xe-dien-ha-noi-2169566.html): các khung giờ cao điểm kín trụ. Chưa có nguồn về giờ thấp điểm bỏ trống. **[TODO]** kiểm lại bài gốc |
| Không biết trụ nào online, offline hoặc hỏng | Kết nối OCPP, quản lý thiết bị | [TODO] chưa có nguồn ở Việt Nam |
| Chỗ bị giữ nhưng người đặt không đến | Phí phạt no-show | [TODO] chưa có nguồn ở Việt Nam |
| Cân bằng tải trong giới hạn công suất trạm | Lập lịch sạc (làm thêm) | [TODO] chưa có nguồn ở Việt Nam |

## 2. Chỉ số thành công

| Mục tiêu | Chỉ số | Ngưỡng |
|---|---|---|
| Đặt chỗ | Số lần đặt trùng khi chạy đồng thời | 0 |
| Ví / sổ cái | Tổng ghi nợ = tổng ghi có; gửi lại cùng idempotency key không tạo giao dịch mới | Luôn đúng |
| Dự báo | MAPE, RMSE thấp hơn baseline trung bình theo giờ | **[TODO]** chốt mức cải thiện tối thiểu |
| Hiệu năng | Độ trễ, thông lượng khi kiểm thử tải bằng k6 | **[TODO]** chốt p95 và số request/giây mục tiêu |

## 3. Phạm vi

Theo các nhãn (bắt buộc) / (làm thêm) trong mindmap (nhãn nằm ở từng nhóm con; nhánh 8 và 9 gán ở cấp nhánh).

**Bắt buộc**
- Nhánh 1: cổng WebSocket OCPP, quản lý thiết bị, trình giả lập trụ sạc
- Nhánh 2: tìm trạm và cổng trống (lọc theo đầu sạc dùng thông tin xe), giữ chỗ chống trùng (khóa Redis, timeout), hủy và no-show
- Nhánh 3: biểu giá theo khung giờ, quy tắc theo nhu cầu (giá trần, giá sàn), minh bạch giá
- Nhánh 4: ví điện tử, sổ cái kế toán kép, độ tin cậy giao dịch (idempotency, Saga, Outbox)
- Nhánh 5: dự báo nhu cầu sạc, chỉ số đánh giá (MAPE, RMSE)
- Nhánh 6: hàng đợi sự kiện, cơ sở dữ liệu, xác thực và bảo mật (JWT middleware FastAPI, phân quyền theo vai trò), triển khai bằng Docker Compose
- Nhánh 7: giao diện người dùng web/PWA (bản đồ trạm, đặt chỗ, ví và lịch sử sạc)
- Nhánh 8: kiểm thử tải, kiểm thử đúng đắn, dữ liệu giả lập
- Nhánh 9: tài khoản (đăng ký, đăng nhập, hồ sơ cơ bản) và xe (loại đầu sạc, công suất tối đa)

**Làm thêm nếu còn thời gian**
- Nhánh 2: thông báo (nhắc giờ, trạng thái phiên sạc)
- Nhánh 4: đối soát cuối ngày và hóa đơn
- Nhánh 5: lập lịch sạc và cân bằng tải (kèm chỉ số thời gian chờ trung bình), gợi ý trạm sạc
- Nhánh 6: quan sát hệ thống (log, metric, cảnh báo)
- Nhánh 7: giao diện vận hành (dashboard trạm, doanh thu, cảnh báo sự cố)

**Ngoài phạm vi**
- Thanh toán thật qua ngân hàng
- Trụ sạc phần cứng thật
- App di động gốc (giao diện là web/PWA, mở bằng trình duyệt trên Android, iOS, macOS và Windows, không cần file APK hay app riêng cho từng hệ điều hành)

## 4. Phân rã top-down (mindmap)

Dự án được phân rã từ mục tiêu lớn xuống module và tác vụ bằng XMind (xem [báo cáo DAY01](../report/Tim_hieu_DAY01_18.12.md)). Mindmap có 9 nhánh chính, 104 nút (nút gốc và 103 topic con), mỗi nhóm con gán nhãn (bắt buộc) hoặc (làm thêm); riêng nhánh 8 và 9 gán nhãn ở cấp nhánh.

![Mindmap nền tảng quản lý trạm sạc xe điện thông minh](<top-down approach using mindmap-XMind tool/mindmap.jpeg>)

File nguồn trong [top-down approach using mindmap-XMind tool/](<top-down approach using mindmap-XMind tool/>):
- [De_tai_1_Tram_sac_EV_v4.xmind](<top-down approach using mindmap-XMind tool/De_tai_1_Tram_sac_EV_v4.xmind>): file gốc, mở bằng XMind.
- [De_tai_1_Tram_sac_EV_v4.md](<top-down approach using mindmap-XMind tool/De_tai_1_Tram_sac_EV_v4.md>): outline văn bản đầy đủ.

| Nhánh | Nội dung chính | Mục liên quan |
|---|---|---|
| 1. Kết nối trụ sạc (OCPP) | Cổng WebSocket OCPP (BootNotification, Heartbeat, StatusNotification, Start/StopTransaction, MeterValues, RemoteStart/RemoteStop); quản lý thiết bị; trình giả lập (nhiều trụ song song, kịch bản lỗi) | Mục tiêu 1 |
| 2. Đặt chỗ | Tìm trạm và cổng trống; giữ chỗ chống trùng (khóa Redis, timeout); hủy và no-show (chính sách hủy, phí phạt); thông báo (làm thêm) | Mục tiêu 2 |
| 3. Giá động | Biểu giá theo khung giờ; quy tắc theo nhu cầu (giá trần, giá sàn, tham số điều chỉnh); minh bạch giá (hiển thị trước khi đặt, lịch sử giá) | Mục tiêu 4 |
| 4. Ví và thanh toán | Ví điện tử (nạp, trừ theo phiên, hoàn tiền); sổ cái kép (không âm số dư, bất biến); idempotency key, Saga, Outbox; đối soát và hóa đơn (làm thêm) | Mục tiêu 3 |
| 5. AI | Dự báo nhu cầu (baseline trung bình theo giờ, gradient boosting hoặc LSTM); chỉ số đánh giá MAPE, RMSE; lập lịch và cân bằng tải (kèm thời gian chờ trung bình), gợi ý trạm (làm thêm) | Mục tiêu 5 |
| 6. Hạ tầng và dữ liệu | Kafka hoặc RabbitMQ; PostgreSQL (người dùng, đặt chỗ, ví) và TimescaleDB (phiên sạc); JWT middleware (FastAPI), phân quyền theo vai trò; Docker Compose; log, metric, cảnh báo (làm thêm) | Mục 5, 6 |
| 7. Giao diện (web/PWA, chạy trên mọi thiết bị) | Người dùng: bản đồ trạm, đặt chỗ, ví và lịch sử sạc. Vận hành (làm thêm): dashboard trạm, doanh thu, cảnh báo sự cố | Mục 3 (phạm vi) |
| 8. Kiểm thử và đánh giá | Tải (k6: đặt chỗ đồng thời, requests/giây, p95); đúng đắn (không đặt trùng, idempotency, số dư khớp sổ cái); dữ liệu giả lập (phân bố giờ cao điểm, công bố giả định) | Mục 2, 10 |
| 9. Tài khoản và xe | Tài khoản (đăng ký, đăng nhập cấp JWT, hồ sơ cơ bản); xe (loại đầu sạc, công suất tối đa); dùng thông tin xe để lọc trạm ở nhánh 2 | Mục 3 (phạm vi) |

Phạm vi (mục 3) lấy theo nhãn bắt buộc/làm thêm trong mindmap.

## 5. Kiến trúc (dự kiến)

```mermaid
graph TD
    SIM["Simulator trụ sạc"] -->|OCPP / WebSocket| GW["OCPP Gateway"]
    GW --> BROKER["Message broker<br/>Kafka / RabbitMQ"]

    BROKER --> STATION["Station / Session<br/>trạng thái, telemetry"]
    BROKER --> RESV["Reservation<br/>tìm trạm, khóa Redis, timeout giữ chỗ, hủy/no-show"]
    BROKER --> WALLET["Wallet<br/>sổ cái kép, idempotency"]
    BROKER --> PRICING["Pricing<br/>giá động, giá sàn/trần"]
    BROKER --> AI["AI service<br/>dự báo nhu cầu; lập lịch, gợi ý trạm (làm thêm)"]

    NOTI["Notification (làm thêm)<br/>nhắc giờ, trạng thái phiên sạc"]
    RECON["Reconciliation (làm thêm)<br/>đối soát cuối ngày, xuất hóa đơn"]
    BROKER -.-> NOTI
    WALLET -.-> RECON

    ACCOUNT["Account / Vehicle<br/>đăng ký, đăng nhập (cấp JWT), xe: đầu sạc, công suất"]

    STATION --> DB[("PostgreSQL + TimescaleDB")]
    RESV --> DB
    WALLET --> DB
    PRICING --> DB
    AI --> DB
    ACCOUNT --> DB

    ACCOUNT -->|"loại đầu sạc, công suất xe<br/>để lọc trạm"| RESV
    RESV --- REDIS[("Redis<br/>lock, cache")]
    WALLET -->|Outbox| BROKER
    RESV <-->|"Saga: đặt chỗ + thanh toán<br/>bù trừ khi một bước lỗi"| WALLET

    WEB["Web/PWA<br/>React / Next.js"] -->|REST| API["API<br/>FastAPI, JWT middleware, phân quyền"]
    API --> ACCOUNT
    API --> RESV
    API --> WALLET
    API --> PRICING
    API -.->|"dashboard vận hành (làm thêm)"| STATION

    PROM["Prometheus (làm thêm)<br/>log, metric, cảnh báo"] --> GRAF["Grafana"]
```

Ranh giới service là thiết kế đề xuất, **[TODO]** chốt lại khi bắt đầu code (có thể gộp thành modular monolith).

## 6. Công nghệ

Đề xuất (repo chưa có code nên chưa xác nhận được với thực tế):

| Thành phần | Công nghệ |
|---|---|
| Backend | Python + FastAPI |
| CSDL | PostgreSQL + TimescaleDB |
| Cache / khóa phân tán | Redis |
| Message broker | Kafka hoặc RabbitMQ (**[TODO]** chọn một) |
| ML | scikit-learn / LightGBM (PyTorch nếu dùng LSTM) |
| Tối ưu (làm thêm) | OR-Tools |
| Frontend | React / Next.js (web/PWA) |
| Kiểm thử tải | k6 |
| Triển khai | Docker Compose |
| CI | GitHub Actions (**[TODO]** không có trong mindmap, chốt có làm không) |
| Giám sát (làm thêm) | Prometheus + Grafana |

## 7. Cấu trúc thư mục

Nét liền: đã có. Nét đứt: dự kiến, chưa tạo.

```mermaid
graph LR
    root["ev-charging-platform/"]
    root --> readme["README.md"]
    root --> topdown["top-down approach using mindmap-XMind tool/<br/>mindmap.jpeg, file .xmind, outline .md"]
    root -.-> backend["backend/<br/>FastAPI: ocpp, account, reservation, wallet, pricing, ai"]
    root -.-> simulator["simulator/<br/>giả lập trụ sạc OCPP"]
    root -.-> frontend["frontend/<br/>web/PWA"]
    root -.-> docs["docs/<br/>assumptions.md, kiến trúc, ADR"]
    root -.-> tests["tests/<br/>kiểm thử đúng đắn"]
    root -.-> loadtest["loadtest/<br/>kịch bản k6"]
    root -.-> compose["docker-compose.yml"]
    root -.-> gha[".github/workflows/"]
```

## 8. Cách chạy

**[TODO]** Chưa có mã nguồn, `docker-compose.yml` hay `requirements` nên chưa có lệnh chạy xác nhận được. Khi có, bổ sung: khởi động hạ tầng (PostgreSQL, Redis, broker), chạy backend, chạy simulator, chạy frontend.

## 9. Dữ liệu và giả định

- Không có dữ liệu trạm sạc thật. Dữ liệu (phiên sạc, nhu cầu theo giờ, vị trí trạm) được **sinh giả lập** theo phân bố giờ cao điểm.
- Các giả định (phân phối nhu cầu, công suất trụ, bảng giá...) ghi tại `docs/assumptions.md` — **[TODO]** file chưa tồn tại, cần tạo cùng bộ sinh dữ liệu.

## 10. Kiểm thử và đánh giá

**[TODO]** Chưa triển khai. Kế hoạch:
- **Đúng đắn (theo nhánh 8):** không đặt trùng; gửi lại cùng idempotency key không nhân đôi giao dịch; số dư luôn khớp sổ cái.
- **Tải (theo nhánh 8):** k6 đặt chỗ đồng thời, đo số yêu cầu mỗi giây và độ trễ p95.
- **Mô hình dự báo:** so với baseline trung bình theo giờ bằng MAPE/RMSE trên tập kiểm tra tách theo thời gian.

## 11. Lộ trình

**[TODO]** Chưa có mốc thời gian. Thứ tự đề xuất:
1. Simulator + OCPP gateway, lưu telemetry
2. Tài khoản và xe, JWT middleware, phân quyền; quản lý trạm; tìm trạm và cổng trống (lọc theo đầu sạc)
3. Giữ chỗ chống trùng + khóa Redis; hủy và no-show (chính sách hủy)
4. Ví + sổ cái kép + idempotency, rồi Saga + Outbox; phí phạt hủy/no-show (cần có ví)
5. Giá động (biểu giá, giá trần/sàn, minh bạch giá)
6. Dữ liệu giả lập + dự báo + chỉ số đánh giá
7. Giao diện người dùng web/PWA, kiểm thử tải và đúng đắn, Docker Compose, hoàn thiện báo cáo
8. Làm thêm nếu còn thời gian: thông báo, lập lịch và cân bằng tải, gợi ý trạm, đối soát/hóa đơn, quan sát hệ thống, giao diện vận hành

## 12. Tài liệu liên quan

- [report/Tim_hieu_DAY01_18.12.md](../report/Tim_hieu_DAY01_18.12.md): clean code, SOLID, design pattern, phương pháp top-down và nghiên cứu sản phẩm.
- [Mindmap top-down](<top-down approach using mindmap-XMind tool/>): ảnh, file `.xmind` và outline phân rã dự án (mục 4).
- `docs/assumptions.md`: **[TODO]** chưa có.
