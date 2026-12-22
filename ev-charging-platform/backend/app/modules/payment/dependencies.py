import hmac
from datetime import timedelta

import asyncpg
from fastapi import Depends, Header
from starlette.requests import HTTPConnection

from app.config import settings
from app.modules.ledger.repository import PostgresLedgerRepository
from app.modules.payment.errors import InvalidWebhookSecretError, WebhookNotConfiguredError
from app.modules.payment.penalty import PenaltyPolicy
from app.modules.payment.tariff import TariffPolicy
from app.modules.payment.provider import BankAccount, PaymentProvider, VietQrProvider
from app.modules.payment.repository import PostgresPaymentOrderRepository
from app.modules.payment.service import PaymentService


def build_payment_provider() -> PaymentProvider:
    account = BankAccount(settings.payment_bank_id, settings.payment_account_number, settings.payment_account_name)
    return VietQrProvider(account, settings.payment_qr_base_url, settings.payment_qr_template)


def build_penalty_policy() -> PenaltyPolicy:
    return PenaltyPolicy(settings.penalty_late_cancel_vnd, settings.penalty_no_show_vnd)


def build_tariff_policy() -> TariffPolicy:
    return TariffPolicy(settings.tariff_vnd_per_kwh)


def build_payment_service(pool: asyncpg.Pool) -> PaymentService:
    return PaymentService(
        PostgresPaymentOrderRepository(pool),
        PostgresLedgerRepository(pool),
        build_payment_provider(),
        timedelta(minutes=settings.payment_order_lifetime_minutes),
    )


def get_payment_service(connection: HTTPConnection) -> PaymentService:
    return build_payment_service(connection.app.state.pool)


def get_webhook_secret() -> str | None:
    return settings.payment_webhook_secret


def require_webhook_secret(
    provided: str | None = Header(default=None, alias="X-Webhook-Secret"),
    expected: str | None = Depends(get_webhook_secret),
) -> None:
    """Chỉ cho qua thông báo mang đúng khóa bí mật; so sánh thời gian cố định để không lộ khóa qua độ trễ."""
    if not expected:
        raise WebhookNotConfiguredError()
    if provided is None or not hmac.compare_digest(provided.encode(), expected.encode()):
        raise InvalidWebhookSecretError()
