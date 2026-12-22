from datetime import UTC, datetime
from urllib.parse import parse_qs, urlsplit

from app.modules.ledger.models import TransferKind
from app.modules.payment.models import OrderStatus, PaymentOrder
from app.modules.payment.provider import BankAccount, VietQrProvider

ACCOUNT = BankAccount("VCB", "0123456789", "EV CHARGING DEMO")
ORDER = PaymentOrder(7, 1, TransferKind.PENALTY, 20_000, "reservation:3", datetime(2026, 12, 22, tzinfo=UTC),
                     OrderStatus.PENDING, "EV7")


def provider(base_url="https://img.vietqr.io/image/") -> VietQrProvider:
    return VietQrProvider(ACCOUNT, base_url, "compact2")


def test_qr_link_carries_bank_account_amount_and_reference():
    link = urlsplit(provider().instructions_for(ORDER).qr_url)
    assert f"{link.scheme}://{link.netloc}{link.path}" == "https://img.vietqr.io/image/VCB-0123456789-compact2.png"
    assert parse_qs(link.query) == {"amount": ["20000"], "addInfo": ["EV7"], "accountName": ["EV CHARGING DEMO"]}


def test_account_name_with_spaces_is_percent_encoded_not_plus_encoded():
    assert "accountName=EV%20CHARGING%20DEMO" in provider().instructions_for(ORDER).qr_url


def test_instructions_repeat_the_details_for_a_manual_transfer():
    instructions = provider().instructions_for(ORDER)
    assert (instructions.bank_id, instructions.account_number, instructions.account_name) == (
        "VCB", "0123456789", "EV CHARGING DEMO")
    assert (instructions.amount, instructions.reference) == (20_000, "EV7")


def test_trailing_slash_in_the_base_url_does_not_double_up():
    assert "/image//" not in provider("https://img.vietqr.io/image/").instructions_for(ORDER).qr_url
