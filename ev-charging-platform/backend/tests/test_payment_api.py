import asyncio

import pytest

from app.main import app
from app.modules.ledger.models import TransferKind
from app.modules.payment.dependencies import get_webhook_secret
from tests.conftest import WEBHOOK_SECRET


def my_id(client, headers) -> int:
    return client.get("/me", headers=headers).json()["id"]


def make_order(payments, user_id, source_key="reservation:1", amount=20_000):
    return asyncio.run(payments.create_order(user_id, TransferKind.PENALTY, amount, source_key))


@pytest.mark.parametrize("url", ["/me/orders", "/me/orders/1/payment"])
def test_endpoints_ask_the_user_to_log_in(client, url):
    assert client.get(url).status_code == 401


def test_orders_list_shows_only_my_orders_without_internal_fields(client, user_headers, other_user_headers, payments):
    mine = make_order(payments, my_id(client, user_headers), "reservation:1")
    make_order(payments, my_id(client, other_user_headers), "reservation:2")
    response = client.get("/me/orders", headers=user_headers)
    assert response.status_code == 200
    (order,) = response.json()
    assert set(order) == {"id", "kind", "amount", "status", "expires_at", "reference"}
    assert (order["id"], order["kind"], order["amount"], order["status"]) == (mine.id, "penalty", 20_000, "pending")


def test_orders_list_is_empty_for_a_user_without_orders(client, user_headers):
    assert client.get("/me/orders", headers=user_headers).json() == []


def test_payment_instructions_give_the_qr_link_and_transfer_details(client, user_headers, payments):
    order = make_order(payments, my_id(client, user_headers))
    response = client.get(f"/me/orders/{order.id}/payment", headers=user_headers)
    assert response.status_code == 200
    body = response.json()
    assert set(body) == {"qr_url", "bank_id", "account_number", "account_name", "amount", "reference"}
    assert body["amount"] == 20_000 and body["reference"] == order.reference
    assert f"addInfo={order.reference}" in body["qr_url"]


def test_someone_elses_order_is_404_with_guidance(client, user_headers, other_user_headers, payments):
    order = make_order(payments, my_id(client, other_user_headers))
    response = client.get(f"/me/orders/{order.id}/payment", headers=user_headers)
    assert response.status_code == 404
    assert "GET /me/orders" in response.json()["detail"]


def test_a_paid_order_has_no_payment_instructions_any_more(client, user_headers, payments):
    order = make_order(payments, my_id(client, user_headers))
    asyncio.run(payments.mark_paid(order.reference, 20_000))
    assert client.get(f"/me/orders/{order.id}/payment", headers=user_headers).status_code == 409
    assert client.get("/me/orders", headers=user_headers).json()[0]["status"] == "paid"


# --- webhook ngân hàng ---

AUTH = {"X-Webhook-Secret": WEBHOOK_SECRET}


def notice(order, amount=20_000) -> dict:
    return {"reference": order.reference, "amount": amount}


def test_bank_notice_with_the_right_secret_marks_the_order_paid(client, user_headers, payments):
    order = make_order(payments, my_id(client, user_headers))
    response = client.post("/payments/webhook", json=notice(order), headers=AUTH)
    assert response.status_code == 200
    assert response.json() == {"order_id": order.id, "status": "paid"}
    assert client.get("/me/orders", headers=user_headers).json()[0]["status"] == "paid"


def test_a_repeated_bank_notice_is_accepted_again(client, user_headers, payments):
    order = make_order(payments, my_id(client, user_headers))
    for _ in range(2):
        assert client.post("/payments/webhook", json=notice(order), headers=AUTH).status_code == 200
    assert len(payments._ledger.transfers) == 1


@pytest.mark.parametrize("headers", [{}, {"X-Webhook-Secret": "wrong-secret-0123456789"}])
def test_bank_notice_without_the_right_secret_is_refused_and_changes_nothing(client, user_headers, payments, headers):
    order = make_order(payments, my_id(client, user_headers))
    response = client.post("/payments/webhook", json=notice(order), headers=headers)
    assert response.status_code == 401 and "X-Webhook-Secret" in response.json()["detail"]
    assert client.get("/me/orders", headers=user_headers).json()[0]["status"] == "pending"


def test_webhook_is_off_when_no_secret_is_configured(client, user_headers, payments):
    app.dependency_overrides[get_webhook_secret] = lambda: None
    order = make_order(payments, my_id(client, user_headers))
    response = client.post("/payments/webhook", json=notice(order), headers=AUTH)
    assert response.status_code == 503 and "PAYMENT_WEBHOOK_SECRET" in response.json()["detail"]


def test_bank_notice_with_a_wrong_amount_is_422(client, user_headers, payments):
    order = make_order(payments, my_id(client, user_headers))
    assert client.post("/payments/webhook", json=notice(order, 5_000), headers=AUTH).status_code == 422
    assert client.get("/me/orders", headers=user_headers).json()[0]["status"] == "pending"


def test_bank_notice_for_an_unknown_reference_is_404(client):
    assert client.post("/payments/webhook", json={"reference": "EV999", "amount": 1}, headers=AUTH).status_code == 404


@pytest.mark.parametrize("body", [{"reference": "", "amount": 1}, {"reference": "EV1", "amount": 0}, {"amount": 1}])
def test_malformed_bank_notice_is_422(client, body):
    assert client.post("/payments/webhook", json=body, headers=AUTH).status_code == 422


# --- admin xác nhận tay ---

def test_admin_can_confirm_someones_order(client, admin_headers, user_headers, payments):
    order = make_order(payments, my_id(client, user_headers))
    response = client.post(f"/admin/orders/{order.id}/confirm", headers=admin_headers)
    assert response.status_code == 200 and response.json()["status"] == "paid"
    assert client.get("/me/orders", headers=user_headers).json()[0]["status"] == "paid"
    assert client.post(f"/admin/orders/{order.id}/confirm", headers=admin_headers).status_code == 200  # gọi lại vẫn ổn


def test_a_normal_user_cannot_confirm_even_their_own_order(client, user_headers, payments):
    order = make_order(payments, my_id(client, user_headers))
    assert client.post(f"/admin/orders/{order.id}/confirm", headers=user_headers).status_code == 403
    assert client.get("/me/orders", headers=user_headers).json()[0]["status"] == "pending"


def test_confirming_needs_a_login_and_an_existing_order(client, admin_headers):
    assert client.post("/admin/orders/1/confirm").status_code == 401
    assert client.post("/admin/orders/999/confirm", headers=admin_headers).status_code == 404
