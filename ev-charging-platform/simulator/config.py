"""Địa chỉ backend và tài khoản quản trị mà mọi script của simulator dùng chung (đọc từ biến môi trường)."""
import os

CENTRAL_SYSTEM_URL = os.getenv("CENTRAL_SYSTEM_URL", "ws://localhost:8000/ocpp")
API_URL = os.getenv("API_URL", "http://localhost:8000")
ADMIN_EMAIL = os.getenv("ADMIN_EMAIL", "admin@example.com")
ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD", "admin-password-1")
# Khóa ngân hàng giả gửi kèm khi báo đã nhận tiền; phải trùng PAYMENT_WEBHOOK_SECRET của backend.
WEBHOOK_SECRET = os.getenv("PAYMENT_WEBHOOK_SECRET", "")
