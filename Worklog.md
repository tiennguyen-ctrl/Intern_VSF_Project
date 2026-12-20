# Worklog

Dự án: Nền tảng quản lý trạm sạc xe điện thông minh.

| Ngày | Công việc đã làm | Kết quả / còn tồn đọng |
|---|---|---|
| 19/12/2026 | - Phân rã top-down bằng mindmap (9 nhánh, phân loại bắt buộc và làm thêm).<br>- Viết tài liệu dự án: mục tiêu, phạm vi, công nghệ, kiểm thử, lộ trình.<br>- Bổ sung pain point kèm nguồn trong nước; vẽ lại sơ đồ kiến trúc.<br>- Tạo repository riêng cho dự án trên GitHub. | - Tài liệu và mindmap đã khớp nhau.<br>- 3 pain point chưa có nguồn trực tiếp ở Việt Nam. |
| 20/12/2026 | - Chốt Kafka; danh sách trụ lưu PostgreSQL, phiên sạc lưu TimescaleDB.<br>- Dựng khung dự án: backend FastAPI, trình giả lập, Docker Compose.<br>- Hoàn thành nhánh 1 (OCPP): cổng WebSocket 6 bản tin, quản lý thiết bị, lưu phiên sạc, lệnh từ xa, giả lập nhiều trụ với kịch bản lỗi.<br>- Thêm CI (GitHub Actions) chạy pytest mỗi lần push; lần chạy đầu thành công.<br>- Tạo dữ liệu demo (8 trụ, 80 phiên sạc, 351 mẫu số đo) để thử hệ thống. | - 42 kiểm thử đạt, đã chạy trên database thật.<br>- Chưa kiểm tra idTag (nhánh 9); API chưa yêu cầu đăng nhập.<br>- Mindmap còn ghi "Kafka hoặc RabbitMQ".<br>- Chưa quyết: tài liệu giả định dữ liệu. |
