import asyncio
from datetime import datetime, timedelta, UTC

import jwt
import pytest

from app.modules.account.errors import InvalidTokenError
from app.modules.account.passwords import hash_password, verify_password
from app.modules.account.tokens import TokenIssuer

CREDENTIALS = {"email": "an@example.com", "password": "password-123"}


def test_password_hash_verifies_only_the_right_password():
    stored = hash_password("password-123")
    assert verify_password("password-123", stored)
    assert not verify_password("wrong-password", stored)
    assert "password-123" not in stored


def test_password_hashes_use_different_salts():
    assert hash_password("password-123") != hash_password("password-123")


def test_verify_password_rejects_malformed_hash():
    assert not verify_password("password-123", "not-a-hash")


def test_token_round_trip():
    issuer = TokenIssuer("secret-0123456789-0123456789-ab", 5)
    assert issuer.user_id_from(issuer.issue(7)) == 7


def test_token_rejects_wrong_secret_and_expired():
    issuer = TokenIssuer("secret-0123456789-0123456789-ab", 5)
    other = TokenIssuer("another-0123456789-0123456789-c", 5)
    with pytest.raises(InvalidTokenError):
        issuer.user_id_from(other.issue(1))
    past = datetime.now(UTC) - timedelta(minutes=1)
    expired = jwt.encode({"sub": "1", "exp": past}, "secret-0123456789-0123456789-ab", algorithm="HS256")
    with pytest.raises(InvalidTokenError):
        issuer.user_id_from(expired)
    with pytest.raises(InvalidTokenError):
        issuer.user_id_from("garbage")


def test_register_login_and_read_profile(client):
    created = client.post("/auth/register", json={**CREDENTIALS, "full_name": "An"})
    assert created.status_code == 201 and created.json()["role"] == "user"
    assert "password" not in created.text
    login = client.post("/auth/login", json=CREDENTIALS)
    assert login.status_code == 200 and login.json()["token_type"] == "bearer"
    headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
    me = client.get("/me", headers=headers)
    assert me.json()["email"] == "an@example.com"


def test_register_rejects_duplicate_email_ignoring_case(client):
    client.post("/auth/register", json={**CREDENTIALS, "full_name": "An"})
    again = client.post("/auth/register", json={**CREDENTIALS, "email": "AN@example.com", "full_name": "An"})
    assert again.status_code == 409


@pytest.mark.parametrize("body", [
    {"email": "not-an-email", "password": "password-123", "full_name": "An"},
    {"email": "an@example.com", "password": "short", "full_name": "An"},
    {"email": "an@example.com", "password": "password-123", "full_name": ""},
])
def test_register_validates_input(client, body):
    assert client.post("/auth/register", json=body).status_code == 422


def test_login_fails_for_wrong_password_and_unknown_email(client):
    client.post("/auth/register", json={**CREDENTIALS, "full_name": "An"})
    assert client.post("/auth/login", json={**CREDENTIALS, "password": "wrong-password"}).status_code == 401
    assert client.post("/auth/login", json={**CREDENTIALS, "email": "no@example.com"}).status_code == 401


def test_profile_requires_valid_token(client):
    assert client.get("/me").status_code == 401
    assert client.get("/me", headers={"Authorization": "Bearer garbage"}).status_code == 401


def test_update_full_name(client, user_headers):
    response = client.patch("/me", json={"full_name": "Tên mới"}, headers=user_headers)
    assert response.json()["full_name"] == "Tên mới"


def test_vehicles_belong_to_their_owner(client, user_headers, accounts):
    created = client.post(
        "/me/vehicles", json={"connector_type": "CCS2", "max_power_kw": 100}, headers=user_headers
    )
    assert created.status_code == 201
    assert client.get("/me/vehicles", headers=user_headers).json() == [created.json()]
    asyncio.run(accounts.register("other@example.com", "password-123", "Other"))
    token = asyncio.run(accounts.login("other@example.com", "password-123"))
    other = {"Authorization": f"Bearer {token}"}
    assert client.get("/me/vehicles", headers=other).json() == []


def test_vehicle_rejects_bad_input(client, user_headers):
    for body in ({"connector_type": "Tesla", "max_power_kw": 50}, {"connector_type": "CCS2", "max_power_kw": 0}):
        assert client.post("/me/vehicles", json=body, headers=user_headers).status_code == 422


def test_responses_expose_only_declared_fields(client, user_headers):
    assert set(client.get("/me", headers=user_headers).json()) == {"id", "email", "full_name", "role", "id_tag"}
    vehicle = client.post("/me/vehicles", json={"connector_type": "CCS2", "max_power_kw": 50}, headers=user_headers)
    assert set(vehicle.json()) == {"id", "connector_type", "max_power_kw"}
    token = client.post("/auth/login", json={"email": "driver@example.com", "password": "password-123"})
    assert set(token.json()) == {"access_token", "token_type"}


def test_every_user_gets_a_distinct_short_id_tag_shown_in_the_profile(client):
    tags = []
    for number in range(3):
        body = {"email": f"user{number}@example.com", "password": "password-123", "full_name": "N"}
        created = client.post("/auth/register", json=body).json()
        token = client.post("/auth/login", json=body).json()["access_token"]
        profile = client.get("/me", headers={"Authorization": f"Bearer {token}"}).json()
        assert profile["id_tag"] == created["id_tag"]
        tags.append(created["id_tag"])
    assert len(set(tags)) == 3 and all(0 < len(tag) <= 20 for tag in tags)  # OCPP: idTag tối đa 20 ký tự


def test_changing_the_name_keeps_the_id_tag(client, user_headers):
    before = client.get("/me", headers=user_headers).json()["id_tag"]
    after = client.patch("/me", json={"full_name": "Tên mới"}, headers=user_headers).json()["id_tag"]
    assert before == after

