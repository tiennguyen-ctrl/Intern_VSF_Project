"""Ngân hàng giả: báo cho backend là đã nhận tiền của một đơn, như webhook của ngân hàng thật.

Cách dùng:  python fake_bank.py <mã tham chiếu của đơn> <số tiền>      ví dụ: python fake_bank.py EV12 20000
Mã tham chiếu và số tiền lấy từ hướng dẫn thanh toán của đơn (GET /me/orders/{id}/payment).
Khóa bí mật đọc từ biến môi trường PAYMENT_WEBHOOK_SECRET (phải trùng với backend); địa chỉ backend: xem config.py.
"""
import sys
import urllib.error

from backend_api import post_json
from config import WEBHOOK_SECRET

USAGE = "Cách dùng: python fake_bank.py <mã tham chiếu, ví dụ EV12> <số tiền, ví dụ 20000>"
SECRET_HEADER = "X-Webhook-Secret"


def notify_payment(reference: str, amount: int, secret: str) -> dict:
    """Gửi thông báo "đã nhận `amount` đồng, nội dung `reference`"; trả về phản hồi của backend."""
    return post_json("/payments/webhook", {"reference": reference, "amount": amount}, headers={SECRET_HEADER: secret})


def parse_arguments(arguments: list[str]) -> tuple[str, int]:
    if len(arguments) != 2 or not arguments[1].isdigit():
        raise ValueError(USAGE)
    return arguments[0], int(arguments[1])


def main(arguments: list[str]) -> int:
    try:
        reference, amount = parse_arguments(arguments)
        result = notify_payment(reference, amount, WEBHOOK_SECRET)
    except ValueError as error:
        print(error)
        return 2
    except urllib.error.HTTPError as error:
        print(f"Backend từ chối ({error.code}): {error.read().decode('utf-8', 'replace')}")
        return 1
    print(f"Ngân hàng giả đã báo: đơn {result['order_id']} -> {result['status']}")
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")  # tránh lỗi in tiếng Việt trên Windows
    sys.exit(main(sys.argv[1:]))
