# Worklog

Dự án: Nền tảng quản lý trạm sạc xe điện thông minh.

| Ngày | Công việc đã làm | Kết quả / còn tồn đọng |
|---|---|---|
| 19/12/2026 | - Phân rã top-down bằng mindmap (9 nhánh, phân loại bắt buộc và làm thêm).<br>- Viết tài liệu dự án: mục tiêu, phạm vi, công nghệ, kiểm thử, lộ trình.<br>- Bổ sung pain point kèm nguồn trong nước; vẽ lại sơ đồ kiến trúc.<br>- Tạo repository riêng cho dự án trên GitHub. | - Tài liệu và mindmap đã khớp nhau.<br>- 3 pain point chưa có nguồn trực tiếp ở Việt Nam. |
| 20/12/2026 | - Chốt Kafka; danh sách trụ lưu PostgreSQL, phiên sạc lưu TimescaleDB.<br>- Dựng khung dự án: backend FastAPI, trình giả lập, Docker Compose.<br>- Hoàn thành nhánh 1 (OCPP): cổng WebSocket 6 bản tin, quản lý thiết bị, lưu phiên sạc, lệnh từ xa, giả lập nhiều trụ với kịch bản lỗi.<br>- Thêm CI (GitHub Actions) chạy pytest mỗi lần push; lần chạy đầu thành công.<br>- Hoàn thành bước 2: tài khoản và xe, đăng nhập JWT, phân quyền admin/user, đăng ký trụ có vị trí và loại đầu sạc, tìm đầu sạc rảnh theo vị trí và xe; chạy thử đầy đủ bằng Docker, 71 kiểm thử đạt. |
| 21/12/2026 | - Hoàn thành bước 3: giữ chỗ chống trùng (khóa Redis và ràng buộc cơ sở dữ liệu), hủy, tự hết hạn khi không đến, kiểm tra idTag khi bắt đầu sạc; lỗi trả thông báo tiếng Việt kèm cách khắc phục.<br>- Làm sổ cái kép và idempotency; đổi sang thanh toán QR ngân hàng từng lần (bỏ ví nạp tiền).<br>- Rà soát clean code, SOLID và sửa các điểm cần cải thiện; chạy thử đầy đủ bằng Docker. | - Còn lại: đơn thanh toán QR, phí phạt, biểu giá, giao diện, Docker Compose, báo cáo. |
