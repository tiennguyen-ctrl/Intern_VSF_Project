import asyncio

import pytest

from app.modules.account.errors import InvalidTokenError, UserNotFoundError
from app.modules.account.service import AccountService
from app.modules.account.tokens import TokenIssuer
from tests.fakes import InMemoryAccountRepository


def test_token_of_a_user_who_no_longer_exists_is_rejected():
    repository = InMemoryAccountRepository()
    accounts = AccountService(repository, TokenIssuer("test-secret-0123456789-0123456789", 60))
    user = asyncio.run(accounts.register("gone@example.com", "password-123", "Gone"))
    token = asyncio.run(accounts.login("gone@example.com", "password-123"))
    assert asyncio.run(accounts.user_from_token(token)).id == user.id
    del repository.users[user.id]  # tài khoản bị xóa sau khi đã cấp token
    with pytest.raises(InvalidTokenError):
        asyncio.run(accounts.user_from_token(token))


def test_user_is_found_by_id_tag_and_unknown_tag_is_reported():
    accounts = AccountService(InMemoryAccountRepository(), TokenIssuer("test-secret-0123456789-0123456789", 60))
    first = asyncio.run(accounts.register("one@example.com", "password-123", "One"))
    second = asyncio.run(accounts.register("two@example.com", "password-123", "Two"))
    assert asyncio.run(accounts.user_by_id_tag(first.id_tag)).id == first.id
    assert asyncio.run(accounts.user_by_id_tag(second.id_tag)).id == second.id
    with pytest.raises(UserNotFoundError):
        asyncio.run(accounts.user_by_id_tag("TAG1"))  # mã của trụ/thẻ không thuộc tài khoản nào

