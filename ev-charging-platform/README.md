# Nền tảng quản lý trạm sạc xe điện thông minh

> **Trạng thái hiện tại:** thư mục này có README, tài liệu mindmap và backend FastAPI cùng simulator, Docker Compose. Đã có cổng OCPP (Boot, Heartbeat, StatusNotification, StartTransaction, StopTransaction, MeterValues), quản lý thiết bị, lưu phiên sạc (TimescaleDB), lệnh từ xa (RemoteStart, RemoteStop), tài khoản và xe, đăng nhập JWT, phân quyền, quản lý trạm có vị trí và loại đầu sạc, tìm đầu sạc rảnh gần vị trí, giữ chỗ chống trùng (khóa Redis) kèm hủy và tự hết hạn khi không đến, kiểm tra `idTag` khi bắt đầu sạc theo giữ chỗ, sổ cái kép với idempotency, trình giả lập nhiều trụ với kịch bản lỗi và giữ chỗ, dữ liệu demo và CI. Thanh toán QR, phí phạt, giá, giao diện và AI chưa làm. Mọi phần kỹ thuật dưới đây là thiết kế/dự kiến, đánh dấu **[TODO]** nếu chưa làm.

## 1. Bối cảnh và mục tiêu

Backend điều phối mạng trạm sạc xe điện: nhận dữ liệu từ trụ sạc qua OCPP, cho người dùng đặt chỗ, thanh toán qua QR ngân hàng, giá động theo nhu cầu, và AI dự báo nhu cầu sạc (lập lịch và cân bằng tải là phần làm thêm). Bối cảnh ứng dụng: hệ sinh thái Vingroup (V-GREEN, VinFast).

Mục tiêu:

1. Kết nối và giám sát trụ sạc theo chuẩn OCPP (dùng trình giả lập, không cần phần cứng).
2. Đặt chỗ trước, không đặt trùng khi nhiều người đặt đồng thời (khóa phân tán Redis, timeout giữ chỗ).
3. Thanh toán trả thẳng qua QR ngân hàng cho từng khoản (phí sạc, phí phạt), không dùng ví nạp tiền; sổ cái kế toán kép, ghi nhận idempotent; bước xác nhận thanh toán giả lập. Saga và Outbox là hướng phát triển (**[TODO]** chưa quyết).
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
| Thanh toán rườm rà, sợ trừ tiền sai hoặc trừ hai lần | Thanh toán QR từng lần, sổ cái kép, idempotency | [TODO] chưa có nguồn ở Việt Nam |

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
| Sổ cái | Tổng ghi nợ = tổng ghi có; gửi lại cùng idempotency key không ghi thêm | Luôn đúng |
| Dự báo | MAPE, RMSE thấp hơn baseline trung bình theo giờ | **[TODO]** chốt mức cải thiện tối thiểu |
| Hiệu năng | Độ trễ, thông lượng khi kiểm thử tải bằng k6 | **[TODO]** chốt p95 và số request/giây mục tiêu |

## 3. Phạm vi

Theo các nhãn (bắt buộc) / (làm thêm) trong mindmap (nhãn nằm ở từng nhóm con; nhánh 8 và 9 gán ở cấp nhánh).

**Bắt buộc**
- Nhánh 1: cổng WebSocket OCPP, quản lý thiết bị, trình giả lập trụ sạc
- Nhánh 2: tìm trạm và cổng trống (lọc theo đầu sạc dùng thông tin xe), giữ chỗ chống trùng (khóa Redis, timeout), hủy và no-show
- Nhánh 3: biểu giá theo khung giờ, quy tắc theo nhu cầu (giá trần, giá sàn), minh bạch giá
- Nhánh 4: thanh toán QR ngân hàng từng lần (đơn thanh toán, xác nhận giả lập), sổ cái kế toán kép, độ tin cậy giao dịch (idempotency; Saga, Outbox chưa quyết)
- Nhánh 5: dự báo nhu cầu sạc, chỉ số đánh giá (MAPE, RMSE)
- Nhánh 6: hàng đợi sự kiện, cơ sở dữ liệu, xác thực và bảo mật (JWT middleware FastAPI, phân quyền theo vai trò), triển khai bằng Docker Compose
- Nhánh 7: giao diện người dùng web/PWA (bản đồ trạm, đặt chỗ, thanh toán và lịch sử sạc)
- Nhánh 8: kiểm thử tải, kiểm thử đúng đắn, dữ liệu giả lập
- Nhánh 9: tài khoản (đăng ký, đăng nhập, hồ sơ cơ bản) và xe (loại đầu sạc, công suất tối đa)

**Làm thêm nếu còn thời gian**
- Nhánh 2: thông báo (nhắc giờ, trạng thái phiên sạc)
- Nhánh 4: đối soát cuối ngày và hóa đơn
- Nhánh 5: lập lịch sạc và cân bằng tải (kèm chỉ số thời gian chờ trung bình), gợi ý trạm sạc
- Nhánh 6: quan sát hệ thống (log, metric, cảnh báo)
- Nhánh 7: giao diện vận hành (dashboard trạm, doanh thu, cảnh báo sự cố)

**Ngoài phạm vi**
- Thanh toán thật qua ngân hàng: mã QR theo định dạng VietQR nhưng bước xác nhận đã chuyển tiền do "ngân hàng giả" (hoặc quản trị viên xác nhận tay) thay thế; nhận thông báo từ VNPay sandbox dự kiến 24/12/2026 (xem mục 11)
- Trụ sạc phần cứng thật
- App di động gốc (giao diện là web/PWA, mở bằng trình duyệt trên Android, iOS, macOS và Windows, không cần file APK hay app riêng cho từng hệ điều hành)

**Vai trò và quy mô:** hệ thống phục vụ một nhà vận hành có nhiều trụ ở nhiều nơi. Tài khoản `admin` (nhà vận hành) đăng ký và xem toàn bộ trụ, gửi lệnh từ xa; người dùng thường (`user`) chỉ thao tác trên dữ liệu của chính họ. Chưa có khái niệm nhiều nhà cung cấp riêng biệt (mỗi nhà một bộ trụ và quyền), để sau MVP.

## 4. Phân rã top-down (mindmap)

Dự án được phân rã từ mục tiêu lớn xuống module và tác vụ bằng XMind (xem [báo cáo DAY01](../report/Tim_hieu_DAY01_18.12.md)). Mindmap có 9 nhánh chính, 104 nút (nút gốc và 103 topic con), mỗi nhóm con gán nhãn (bắt buộc) hoặc (làm thêm); riêng nhánh 8 và 9 gán nhãn ở cấp nhánh.

![Mindmap nền tảng quản lý trạm sạc xe điện thông minh](<top-down approach using mindmap-XMind tool/mindmap.jpeg>)

File nguồn trong [top-down approach using mindmap-XMind tool/](<top-down approach using mindmap-XMind tool/>):
- [De_tai_1_Tram_sac_EV_v4.xmind](<top-down approach using mindmap-XMind tool/De_tai_1_Tram_sac_EV_v4.xmind>): file gốc, mở bằng XMind.
- [De_tai_1_Tram_sac_EV_v4.md](<top-down approach using mindmap-XMind tool/De_tai_1_Tram_sac_EV_v4.md>): outline văn bản đầy đủ.

| Nhánh | Nội dung chính | Mục liên quan |
|---|---|---|
| 1. Kết nối trụ sạc (OCPP) | Cổng WebSocket OCPP (BootNotification, Heartbeat, StatusNotification, Start/StopTransaction, MeterValues, RemoteStart/RemoteStop); quản lý thiết bị; trình giả lập (nhiều trụ song song, kịch bản lỗi) | Mục tiêu 1 | Xong 20/12/2026 |
| 2. Đặt chỗ | Tìm trạm và cổng trống; giữ chỗ chống trùng (khóa Redis, timeout); hủy và no-show (chính sách hủy, phí phạt); thông báo (làm thêm) | Mục tiêu 2 | Một phần: tìm trạm, giữ chỗ, hủy, tự hết hạn no-show, kiểm tra idTag xong 21/12/2026; phí phạt, thông báo chưa làm |
| 3. Giá động | Biểu giá theo khung giờ; quy tắc theo nhu cầu (giá trần, giá sàn, tham số điều chỉnh); minh bạch giá (hiển thị trước khi đặt, lịch sử giá) | Mục tiêu 4 | Chưa làm |
| 4. Thanh toán (mindmap ghi: ví và thanh toán) | Thanh toán QR ngân hàng cho từng khoản (phí sạc, phí phạt), không có ví nạp tiền; đơn thanh toán, xác nhận giả lập qua webhook; sổ cái kép (tổng hai bên luôn bằng 0); idempotency key; Saga, Outbox (chưa quyết); đối soát và hóa đơn (làm thêm) | Mục tiêu 3 | Một phần: sổ cái kép và idempotency xong 21/12/2026; đơn thanh toán QR, phí phạt chưa làm. Mindmap vẫn ghi ví, chưa cập nhật |
| 5. AI | Dự báo nhu cầu (baseline trung bình theo giờ, gradient boosting hoặc LSTM); chỉ số đánh giá MAPE, RMSE; lập lịch và cân bằng tải (kèm thời gian chờ trung bình), gợi ý trạm (làm thêm) | Mục tiêu 5 | Chưa làm |
| 6. Hạ tầng và dữ liệu | Kafka (mindmap ghi Kafka hoặc RabbitMQ, đã chọn Kafka); PostgreSQL (người dùng, đặt chỗ, sổ cái) và TimescaleDB (phiên sạc); JWT middleware (FastAPI), phân quyền theo vai trò; Docker Compose; log, metric, cảnh báo (làm thêm) | Mục 5, 6 | Một phần: JWT, phân quyền, PostgreSQL, TimescaleDB, Redis (khóa giữ chỗ), Docker Compose đã dùng; Kafka mới chạy trong Compose, backend chưa dùng |
| 7. Giao diện (web/PWA, chạy trên mọi thiết bị) | Người dùng: bản đồ trạm, đặt chỗ, thanh toán QR và lịch sử sạc; chọn vị trí tìm trạm (danh sách khu vực, vị trí trình duyệt, bấm trên bản đồ, nhập địa chỉ). Vận hành (làm thêm): dashboard trạm, doanh thu, cảnh báo sự cố | Mục 3 (phạm vi) | Chưa làm |
| 8. Kiểm thử và đánh giá | Tải (k6: đặt chỗ đồng thời, requests/giây, p95); đúng đắn (không đặt trùng, idempotency, số dư khớp sổ cái); dữ liệu giả lập (phân bố giờ cao điểm, công bố giả định) | Mục 2, 10 | Chưa làm |
| 9. Tài khoản và xe | Tài khoản (đăng ký, đăng nhập cấp JWT, hồ sơ cơ bản); xe (loại đầu sạc, công suất tối đa); dùng thông tin xe để lọc trạm ở nhánh 2 | Mục 3 (phạm vi) | Xong 20/12/2026 (chưa có đổi mật khẩu, quên mật khẩu) |

Phạm vi (mục 3) lấy theo nhãn bắt buộc/làm thêm trong mindmap.

## 5. Kiến trúc (dự kiến)

```mermaid
%%{init: {"flowchart": {"curve": "step", "nodeSpacing": 60, "rankSpacing": 70}}}%%
graph TD
    SIM["Simulator trụ sạc"] -->|OCPP / WebSocket| GW["OCPP Gateway"]
    GW --> BROKER["Message broker<br/>Kafka"]
    WEB["Web/PWA<br/>React / Next.js"] --> API["API<br/>FastAPI, JWT middleware, phân quyền<br/>(có dashboard vận hành, làm thêm)"]

    subgraph MODULES["Các module backend"]
        direction LR
        STATION["Station / Session<br/>trạng thái, telemetry"]
        ACCOUNT["Account / Vehicle<br/>đăng ký, đăng nhập (cấp JWT), xe: đầu sạc, công suất"]
        RESV["Reservation<br/>tìm trạm, khóa Redis (lock, cache), timeout giữ chỗ, hủy/no-show"]
        PAYMENT["Payment / Ledger<br/>đơn thanh toán QR, sổ cái kép, idempotency"]
        PRICING["Pricing<br/>giá động, giá sàn/trần"]
        AI["AI service<br/>dự báo nhu cầu; lập lịch, gợi ý trạm (làm thêm)"]
        NOTI["Notification (làm thêm)<br/>nhắc giờ, trạng thái phiên sạc"]
        RECON["Reconciliation (làm thêm)<br/>đối soát cuối ngày, xuất hóa đơn"]

        ACCOUNT -->|"loại đầu sạc, công suất xe<br/>để lọc trạm"| RESV
        RESV -->|"đơn phạt hủy muộn, no-show<br/>chặn đặt chỗ khi còn nợ phạt"| PAYMENT
        PAYMENT -.-> RECON
        STATION ~~~ PRICING ~~~ AI ~~~ NOTI
    end

    BROKER -->|"sự kiện, Outbox"| MODULES
    API -->|"REST"| MODULES
    MODULES --> DB[("PostgreSQL + TimescaleDB")]

    PROM["Prometheus (làm thêm)<br/>log, metric, cảnh báo"] --> GRAF["Grafana"]
```

Ranh giới service là thiết kế đề xuất, **[TODO]** chốt lại khi bắt đầu code (có thể gộp thành modular monolith).

## 6. Công nghệ

Đã dùng: Python, FastAPI, PostgreSQL, TimescaleDB, Redis, Docker Compose, GitHub Actions; các dòng còn lại là đề xuất, chưa dùng.

| Thành phần | Công nghệ |
|---|---|
| Backend | Python + FastAPI |
| CSDL | PostgreSQL + TimescaleDB |
| Cache / khóa phân tán | Redis |
| Message broker | Kafka |
| ML | scikit-learn / LightGBM (PyTorch nếu dùng LSTM) |
| Tối ưu (làm thêm) | OR-Tools |
| Frontend | React / Next.js (web/PWA) |
| Thanh toán | Mã QR theo định dạng VietQR, xác nhận bằng webhook (ở MVP do "ngân hàng giả" gọi). **[TODO]** kiểm lại định dạng link ảnh QR khi làm |
| Kiểm thử tải | k6 |
| Triển khai | Docker Compose |
| CI | GitHub Actions: ruff, `pytest` kèm độ phủ tối thiểu 90% với PostgreSQL và Redis thật, kiểm thử simulator (file `.github/workflows/ci.yml` ở gốc repo, ngoài mindmap). **[TODO]** workflow cập nhật 21/12/2026 chưa chạy trên GitHub |
| Giám sát (làm thêm) | Prometheus + Grafana |

## 7. Cấu trúc thư mục

Nét liền: đã có. Nét đứt: dự kiến, chưa tạo.

```mermaid
graph LR
    root["ev-charging-platform/"]
    root --> readme["README.md"]
    root --> topdown["top-down approach using mindmap-XMind tool/<br/>mindmap.jpeg, file .xmind, outline .md"]
    root --> backend["backend/<br/>FastAPI: ocpp, device, session, account, vehicle, station, reservation, ledger, payment; kiểm thử trong backend/tests"]
    backend -.-> planned["pricing, ai<br/>dự kiến, chưa tạo"]
    root --> simulator["simulator/<br/>giả lập trụ sạc OCPP, kịch bản lỗi, dữ liệu demo"]
    root -.-> frontend["frontend/<br/>web/PWA"]
    root -.-> docs["docs/<br/>assumptions.md, kiến trúc, ADR"]
    root -.-> loadtest["loadtest/<br/>kịch bản k6"]
    root --> compose["docker-compose.yml, .env.example, .gitignore"]
```

## 8. Cách chạy

```bash
cp .env.example .env
docker compose up --build
```

- Hạ tầng: TimescaleDB (5433 trên máy), Redis (6379), Kafka (9092). Backend: http://localhost:8000/health.
- Đăng ký trụ (lưu trong PostgreSQL):
  Cần token quản trị. Tài khoản quản trị tự tạo khi khởi động nếu có `ADMIN_EMAIL` và `ADMIN_PASSWORD` trong `.env` (xem `.env.example`; đổi `JWT_SECRET` và mật khẩu khi triển khai thật). Đăng nhập lấy token: `curl -X POST localhost:8000/auth/login -H "Content-Type: application/json" -d '{"email":"admin@example.com","password":"admin-password-1"}'`. Đăng ký trụ kèm vị trí và đầu sạc: `POST /charge-points` với `{"id":"CP001","auth_key":"secret-key-1","latitude":21.03,"longitude":105.85,"connectors":[{"connector_id":1,"connector_type":"CCS2","max_power_kw":150}]}` và header `Authorization: Bearer <token>`. Loại đầu sạc: `Type2`, `CCS2`, `CHAdeMO`, `GB/T`.
- Tài khoản người dùng: `POST /auth/register` (email, mật khẩu từ 8 ký tự, họ tên), `POST /auth/login`, `GET` và `PATCH /me`, `GET` và `POST /me/vehicles` (loại đầu sạc, công suất tối đa của xe). Phân quyền: vai trò `admin` được dùng API trụ và lệnh từ xa; vai trò `user` bị trả 403; chưa đăng nhập trả 401.
- Tìm đầu sạc rảnh: `GET /stations/search?latitude=&longitude=&radius_km=` (cần đăng nhập), thêm `vehicle_id` để lọc theo đầu sạc của xe (công suất sạc thực tế là mức nhỏ hơn giữa xe và đầu sạc) hoặc `connector_type`, `min_power_kw`. Chỉ trả đầu sạc đang `Available` của trụ đang online và đã có vị trí, sắp xếp theo khoảng cách. Trụ đăng ký từ trước bước này chưa có vị trí nên không xuất hiện; cần đăng ký lại với vị trí.
- Giữ chỗ (cần đăng nhập): `POST /reservations` với `{"charge_point_id","connector_id","starts_at","ends_at"}` (giờ có múi giờ), `DELETE /reservations/{id}`, `GET /me/reservations`. Khóa Redis chặn đặt trùng khi nhiều người đặt cùng lúc; ràng buộc trong cơ sở dữ liệu là lớp bảo vệ thứ hai. Giữ chỗ chưa bắt đầu sạc sau 15 phút kể từ giờ bắt đầu tự chuyển `expired` (quét mỗi 60 giây). Mọi lỗi trả thông báo tiếng Việt nêu lỗi gì và cách khắc phục (ví dụ trùng giờ trả 409 kèm gợi ý đổi khung giờ).
- Bắt đầu sạc theo giữ chỗ: mỗi tài khoản có `id_tag` (dạng `U{id}`, xem `GET /me`). StartTransaction của `id_tag` đó trên đầu sạc đã giữ chỗ đổi giữ chỗ sang `used`; `idTag` khác (kể cả khách như `TAG1`) bị trả `Blocked`; đầu sạc không có giữ chỗ thì ai cũng sạc được.
- Thanh toán QR (cần đăng nhập): khi phiên sạc của tài khoản dừng, hệ thống tự tạo đơn thanh toán theo biểu giá (phiên của khách như `TAG1` không tạo đơn); hủy muộn hoặc no-show tạo đơn phạt. `GET /me/orders` xem đơn, `GET /me/orders/{id}/payment` lấy thông tin chuyển khoản và link ảnh QR (nội dung chuyển khoản là mã đơn `EV<id>`). Xác nhận đã trả: `POST /payments/webhook` (header `X-Webhook-Secret`, thân `{"reference","amount"}`; sai số tiền trả 422, sai bí mật 401, gửi lại không ghi sổ hai lần), hoặc quản trị viên `POST /admin/orders/{id}/confirm`. Ngân hàng giả: trong `simulator/`, `python fake_bank.py <mã đơn> <số tiền>`. Đơn sạc quá hạn (mặc định 24 giờ) tự chuyển `expired`; đơn phạt không hết hạn. Thông tin tài khoản nhận tiền trong `.env.example` là giá trị giả; tài khoản thật chỉ đặt trong `.env` cá nhân.
- Cấu hình (biến môi trường, xem `backend/app/config.py`): `JWT_SECRET` **bắt buộc** (từ 32 ký tự), `LOG_LEVEL`, và cho giữ chỗ `RESERVATION_GRACE_MINUTES` (15), `RESERVATION_MAX_DURATION_HOURS` (4), `RESERVATION_MAX_ADVANCE_DAYS` (7), `RESERVATION_MAX_ACTIVE` (3), `RESERVATION_EXPIRY_INTERVAL_SECONDS` (60), `RESERVATION_LATE_CANCEL_MINUTES` (30); cho thanh toán `PAYMENT_BANK_ID`, `PAYMENT_ACCOUNT_NUMBER`, `PAYMENT_ACCOUNT_NAME`, `PAYMENT_QR_BASE_URL`, `PAYMENT_QR_TEMPLATE`, `PAYMENT_WEBHOOK_SECRET` (từ 16 ký tự; chưa đặt thì webhook trả 503), `PAYMENT_ORDER_LIFETIME_MINUTES` (1440), `PAYMENT_EXPIRY_INTERVAL_SECONDS` (60), `TARIFF_VND_PER_KWH` (3500), `PENALTY_LATE_CANCEL_VND` (10000), `PENALTY_NO_SHOW_VND` (20000).
- Trụ giả lập: `pip install -r simulator/requirements.txt`, rồi trong `simulator/` chạy `python main.py`. Tự đăng ký trụ qua API bằng tài khoản quản trị (biến `ADMIN_EMAIL`, `ADMIN_PASSWORD`), mỗi trụ cách nhau khoảng 1 km quanh Hồ Gươm, có đầu sạc 2 loại. Biến môi trường: `CHARGE_POINTS` (số trụ chạy song song, mặc định 1; trụ thứ i có mã `CP00i`), `SCENARIO` (`normal`, `idle`, `fault`, `disconnect`, `reserved` hoặc `mixed`), `HEARTBEAT_COUNT` (số lần Heartbeat, cũng là thời gian trụ còn kết nối để nhận lệnh từ xa). Kịch bản: `normal` là một phiên sạc bình thường; `fault` là trụ báo Faulted giữa phiên; `disconnect` là mất kết nối giữa phiên rồi kết nối lại và báo dừng; `idle` chỉ chờ lệnh từ xa; `reserved` tự tạo tài khoản demo, giữ chỗ đầu sạc 1 rồi cho khách `TAG1` thử sạc (bị chặn) trước khi người giữ chỗ sạc; `mixed` chia đều ba kịch bản đầu cho các trụ. Chạy bằng `python main.py` trong `simulator/` (không dùng `python -I`). Xem trạng thái trụ: `GET /charge-points`.
- Dữ liệu demo: trong `simulator/`, `python seed_demo.py` tạo 8 trụ, mỗi trụ 10 phiên sạc (kèm số đo điện) rải trong 7 ngày qua, đi qua cổng OCPP thật. Chạy lại sẽ tạo thêm phiên (không xóa dữ liệu cũ). Tùy chỉnh bằng `CHARGE_POINTS`, `SESSIONS_PER_POINT`, `DAYS`, `SEED`.
- Lệnh từ xa (trụ phải đang kết nối): `POST /charge-points/{id}/remote-start` với `{"id_tag":"APP1","connector_id":1}`; `POST /charge-points/{id}/remote-stop` với `{"transaction_id":1}`. Trả 409 nếu trụ không kết nối, 504 nếu trụ không trả lời, 502 nếu trụ báo lỗi.
- Kiểm thử: trong `backend/`, `pip install -r requirements-dev.txt` rồi `python -m pytest`. Có PostgreSQL và Redis thật (`docker compose up -d timescaledb redis`) thì đặt `INTEGRATION_DATABASE_URL=postgresql://ev:ev@localhost:5433/ev` và `INTEGRATION_REDIS_URL=redis://localhost:6379/0` để chạy thêm kiểm thử tích hợp (thiếu hai biến thì tự bỏ qua); thêm `--cov=app --cov-fail-under=90` để kiểm độ phủ; `ruff check app tests ../simulator --config ruff.toml` để kiểm mã. Kiểm thử simulator: `python -m pytest` trong `simulator/`.

Đã kiểm tra (20/12/2026): `docker compose up` chạy đủ 4 dịch vụ; hai bảng được tạo tự động trong PostgreSQL; đăng ký trụ (trùng trả 409); trụ giả lập kết nối, gửi Boot, Status, Heartbeat và dữ liệu được lưu đúng; trạng thái chuyển online khi kết nối, offline khi ngắt; sai khóa bị từ chối (403). Phiên sạc giả lập (Start, 3 MeterValues, Stop) được lưu đúng vào bảng phiên sạc và bảng số đo (hypertable TimescaleDB). Lệnh từ xa: trụ chưa kết nối trả 409; RemoteStart được trụ chấp nhận rồi trụ gửi StartTransaction (phiên mới lưu đúng); RemoteStop sai mã giao dịch bị trụ từ chối, đúng mã thì phiên dừng với lý do `Remote`. Trình giả lập: 6 trụ chạy song song kịch bản `mixed`, mỗi trụ có đúng 1 phiên đã dừng; trụ mất kết nối chuyển offline và phiên dở dang được báo dừng (`PowerLoss`) sau khi kết nối lại; trụ hỏng ghi trạng thái `Faulted` (`GroundFailure`) và phiên dừng với lý do `Other`. Dữ liệu demo: 8 trụ, 80 phiên sạc, 351 mẫu số đo, phân bố nhiều ở giờ cao điểm. Bước 2 (20/12/2026): đăng ký, đăng nhập, thêm xe; người dùng thường gọi API trụ bị 403, chưa đăng nhập bị 401; đăng ký trụ có vị trí và đầu sạc, trụ kết nối và báo `Available` thì tìm thấy theo xe (CCS2, công suất sạc bị giới hạn bởi xe), đầu đang sạc và trụ ngắt kết nối thì không còn trong kết quả. Lỗi tìm thấy khi chạy thật: bảng đầu sạc bắt buộc `error_code`, đã sửa. 71 kiểm thử `pytest` đạt; CI của các commit trước thành công.

Đã kiểm tra (21/12/2026): đặt chỗ, hủy, trùng giờ trả 409 kèm gợi ý, quá giới hạn trả 422; giữ chỗ không đến tự chuyển `expired` và nhả đầu sạc; người giữ chỗ sạc được (giữ chỗ chuyển `used`, không bị coi là no-show), khách `TAG1` bị `Blocked` và không tạo phiên sạc; đặt trùng lên đầu sạc đang sạc theo giữ chỗ trả 409. Sổ cái: mỗi khoản ghi hai dòng cân bằng, gửi lại cùng khóa chỉ ghi một lần, 8 yêu cầu đồng thời cùng khóa chỉ ghi một lần. Khi chạy thật phát hiện và sửa: so sánh kiểu thời gian trong truy vấn giữ chỗ cần ép kiểu tường minh (kiểm thử với kho giả không bắt được). 275 kiểm thử backend đạt (có PostgreSQL và Redis thật), độ phủ 99%, 13 kiểm thử simulator đạt, ruff không lỗi.

Đã kiểm tra (22/12/2026, chạy thật với PostgreSQL và Redis): đơn thanh toán và link QR; webhook sai bí mật 401, sai số tiền 422, gửi lại không ghi sổ hai lần; quản trị viên xác nhận (người dùng thường bị 403); đơn sạc quá hạn tự hết hạn; hủy muộn tạo đơn phạt 10.000, chặn đặt chỗ mới (409) đến khi trả qua ngân hàng giả; no-show tạo đơn phạt 20.000 qua vòng quét nền. Trọn vòng phiên sạc thật đến đơn thanh toán bằng simulator chưa chạy, mới có kiểm thử tự động. Dữ liệu thử đã dọn.

**Giới hạn đã biết:** dừng sạc sớm thì phần còn lại của khung giờ giữ chỗ vẫn bị chặn; phiên sạc kéo dài sang khung giờ giữ chỗ kế tiếp chưa bị chặn; chưa có action `Authorize` của OCPP; giới hạn số giữ chỗ cùng lúc chưa an toàn khi nhiều yêu cầu đến đồng thời; tìm trạm chỉ xét trạng thái đầu sạc lúc này, chưa tính khung giờ giữ chỗ; tìm trạm đọc hết đầu sạc rảnh rồi lọc bằng Python (đủ cho demo). Bảo mật: khóa xác thực trụ băm SHA-256 không muối và gửi qua Basic Auth trên `ws://` không mã hóa; chưa giới hạn số lần đăng nhập sai. Chưa có đổi mật khẩu, quên mật khẩu, thu hồi token. Việc tạo bảng hiện dùng một file SQL chạy khi khởi động; chuyển sang công cụ migration (Alembic) khi có nhiều bảng. Kafka mới chạy, backend chưa dùng. Thanh toán: tạo đơn phạt thất bại chỉ ghi nhật ký (có thể mất khoản phạt, vì Outbox chưa làm); cột `expires_at` của đơn phạt chưa dùng; phiên của khách không tính tiền; đơn sạc chưa trả không chặn đặt chỗ; một biểu giá cho mọi trạm; định dạng link ảnh QR mới kiểm qua nguồn bên thứ ba nên base URL và mẫu đều cấu hình được.

## 9. Dữ liệu và giả định

- Dữ liệu demo (`simulator/seed_demo.py`) là dữ liệu giả để thử hệ thống: nhiều phiên hơn ở giờ cao điểm sáng và chiều tối, công suất 7, 11 hoặc 22 kW, thời lượng 20 đến 90 phút. Các con số này là giả định tạm, chưa phải giả định chính thức (xem [TODO] bên dưới).
- Không có dữ liệu trạm sạc thật. Dữ liệu (phiên sạc, nhu cầu theo giờ, vị trí trạm) được **sinh giả lập** theo phân bố giờ cao điểm.
- Chính sách giữ chỗ là giả định tạm của nhóm, chưa có yêu cầu chính thức, đổi được bằng biến môi trường: tối đa 4 giờ mỗi giữ chỗ, đặt trước tối đa 7 ngày, tối đa 3 giữ chỗ cùng lúc, ân hạn 15 phút (cũng là dung sai đến sớm), quét no-show mỗi 60 giây. Phí phạt (đã làm, số tiền cố định, đổi bằng biến môi trường, sẽ điều chỉnh sau): hủy muộn 10.000 đồng (trong 30 phút trước giờ bắt đầu hoặc sau giờ bắt đầu), no-show 20.000 đồng; còn nợ phạt thì không đặt được giữ chỗ mới. Biểu giá cố định 3.500 đồng/kWh cho mọi trạm, làm tròn lên đồng.
- Các giả định (phân phối nhu cầu, công suất trụ, bảng giá...) ghi tại `docs/assumptions.md` — **[TODO]** file chưa tồn tại; cần tạo để chốt các con số mà `seed_demo.py` đang dùng tạm.

## 10. Kiểm thử và đánh giá

**Đã có:** 424 kiểm thử `pytest` backend (OCPP, thiết bị, tài khoản, xe, JWT, phân quyền, tìm trạm, giữ chỗ và hết hạn, kiểm tra idTag, sổ cái, đơn thanh toán, phí phạt, biểu giá, thông báo lỗi, cấu hình, khởi động) và 22 kiểm thử simulator; độ phủ backend 99% (CI đặt ngưỡng 90%). Kiểm thử tích hợp chạy với PostgreSQL và Redis thật (đặt trùng đồng thời, khóa Redis, sổ cái, hết hạn no-show); đã kiểm chứng đột biến (cố ý làm hỏng mã để xem kiểm thử có bắt được) cho các luật giữ chỗ, kiểm tra idTag và sổ cái.

**[TODO]** Chưa có, theo nhánh 8:
- **Đúng đắn:** thanh toán QR, phí phạt và biểu giá đã có kiểm thử tự động và chạy thử Docker; còn thiếu chạy trọn vòng bằng simulator từ phiên sạc đến đơn thanh toán; không đặt trùng và idempotency của sổ cái đã có.
- **Tải:** k6 đặt chỗ đồng thời, đo số yêu cầu mỗi giây và độ trễ p95.
- **Mô hình dự báo:** so với baseline trung bình theo giờ bằng MAPE/RMSE trên tập kiểm tra tách theo thời gian.
- Chạy workflow CI mới (PostgreSQL và Redis thật, độ phủ) trên GitHub lần đầu.

## 11. Lộ trình

Hạn nộp MVP: **29/12/2026**. Thứ tự đề xuất (trạng thái tính đến 22/12/2026):

| Bước | Việc | Nhánh mindmap | Trạng thái |
|---|---|---|---|
| 1 | Simulator + OCPP gateway, lưu telemetry | 1 (OCPP), 6 (TimescaleDB) | Xong 20/12/2026 (kiểm tra idTag làm ở bước 3) |
| 2 | Tài khoản và xe, JWT middleware, phân quyền; quản lý trạm; tìm trạm và cổng trống (lọc theo đầu sạc) | 9 (tài khoản và xe), 6 (JWT, phân quyền), 2 (tìm trạm) | Xong 20/12/2026 |
| 3 | Giữ chỗ chống trùng + khóa Redis; hủy và no-show (chính sách hủy) | 2 (đặt chỗ) | Xong 21/12/2026 (phí phạt làm ở bước 4) |
| 4 | Thanh toán QR từng lần (bỏ ví nạp tiền): sổ cái kép + idempotency, đơn thanh toán và xác nhận giả lập qua webhook, phí phạt hủy/no-show (chặn đặt chỗ khi còn nợ phạt); Saga + Outbox chưa quyết | 4 (thanh toán), 2 (phí phạt) | Gần xong 22/12/2026: sổ cái kép, đơn thanh toán QR, xác nhận giả lập và thủ công, phí phạt, tính tiền theo biểu giá cố định; còn VNPay sandbox (24/12) |
| 5 | Giá động (biểu giá, giá trần/sàn, minh bạch giá) | 3 (giá động) | Mới có biểu giá cố định 22/12/2026; giá động chưa làm |
| 6 | Dữ liệu giả lập + dự báo + chỉ số đánh giá | 8 (dữ liệu giả lập), 5 (AI) | Chưa làm |
| 7 | Giao diện người dùng web/PWA, gồm chọn vị trí tìm trạm theo thứ tự: danh sách khu vực có sẵn, nút vị trí trình duyệt, bấm trên bản đồ (Leaflet/OpenStreetMap), nhập địa chỉ (geocoding), cắt từ dưới lên nếu thiếu giờ; nối bấm "Bắt đầu sạc" (`POST /reservations/{id}/start` gửi RemoteStart bằng `id_tag` của người dùng); kiểm thử tải và đúng đắn, Docker Compose, hoàn thiện báo cáo | 7 (giao diện), 8 (kiểm thử), 6 (Docker Compose) | Chưa làm |
| 8 | Làm thêm nếu còn thời gian: thông báo, lập lịch và cân bằng tải, gợi ý trạm, đối soát/hóa đơn, quan sát hệ thống, giao diện vận hành | 2 (thông báo), 5 (lập lịch, gợi ý), 4 (đối soát, hóa đơn), 6 (quan sát), 7 (giao diện vận hành) | Chưa làm |

**Việc đã nhận diện, làm ở các phần sau:** tìm trạm theo khung giờ (`starts_at`, `ends_at`) để "hết chỗ" tính theo giữ chỗ; tích hợp VNPay (sandbox) để biết khách đã trả hay chưa, thay cho webhook ngân hàng giả: thêm `VnpayProvider`, kiểm tra chữ ký thông báo, ước 3–4 giờ, dự kiến 24/12/2026, cần đăng ký sandbox và địa chỉ công khai (ngrok) từ trước, nếu chưa có khóa thì giữ luồng giả lập; xác minh email bằng mã OTP khi đăng ký (bản gửi email giả, mã ghi ra nhật ký; dự kiến 23/12/2026, làm trước giao diện để form đăng ký dùng được; cắt nếu thiếu giờ); tách quản lý xe khỏi dịch vụ tài khoản (xong 22/12/2026); `docs/assumptions.md`. **Đề xuất rút gọn để kịp 29/12 (chờ xác nhận):** tạm hoãn giá động, dự báo AI, Saga và Outbox, dashboard vận hành; dùng biểu giá cố định.

Số bước là thứ tự nên làm, khác với số nhánh của mindmap (xếp theo chủ đề). Kiểm thử đúng đắn (nhánh 8) nên viết dần cùng từng bước, không đợi đến bước 7.

## 12. Tài liệu liên quan

- [report/Tim_hieu_DAY01_18.12.md](../report/Tim_hieu_DAY01_18.12.md): clean code, SOLID, design pattern, phương pháp top-down và nghiên cứu sản phẩm.
- [Mindmap top-down](<top-down approach using mindmap-XMind tool/>): ảnh, file `.xmind` và outline phân rã dự án (mục 4).
- `docs/assumptions.md`: **[TODO]** chưa có.
