from contextlib import suppress

from app.modules.account.errors import (
    DuplicateEmailError,
    InvalidCredentialsError,
    InvalidTokenError,
    UserNotFoundError,
)
from app.modules.account.models import ROLE_ADMIN, ROLE_USER, User, Vehicle
from app.modules.account.passwords import hash_password, verify_password
from app.modules.account.repository import AccountRepository
from app.modules.account.tokens import TokenIssuer
from app.modules.device.models import ConnectorType


def _normalize(email: str) -> str:
    return email.strip().lower()


class AccountService:
    def __init__(self, repository: AccountRepository, tokens: TokenIssuer) -> None:
        self._repository = repository
        self._tokens = tokens

    async def register(self, email: str, password: str, full_name: str) -> User:
        return await self._repository.add_user(_normalize(email), hash_password(password), full_name, ROLE_USER)

    async def ensure_admin(self, email: str, password: str) -> None:
        """Tạo tài khoản quản trị nếu chưa có (dùng khi khởi động)."""
        with suppress(DuplicateEmailError):  # đã có admin từ lần khởi động trước
            await self._repository.add_user(_normalize(email), hash_password(password), "Administrator", ROLE_ADMIN)

    async def login(self, email: str, password: str) -> str:
        try:
            user = await self._repository.get_user_by_email(_normalize(email))
        except UserNotFoundError as error:
            raise InvalidCredentialsError() from error
        if not verify_password(password, user.password_hash):
            raise InvalidCredentialsError()
        return self._tokens.issue(user.id)

    async def user_from_token(self, token: str) -> User:
        try:
            return await self._repository.get_user(self._tokens.user_id_from(token))
        except UserNotFoundError as error:
            raise InvalidTokenError() from error

    async def user_by_id_tag(self, id_tag: str) -> User:
        """Người dùng sở hữu `id_tag`; ném UserNotFoundError nếu mã không thuộc ai."""
        return await self._repository.get_user_by_id_tag(id_tag)

    async def update_full_name(self, user_id: int, full_name: str) -> User:
        return await self._repository.update_full_name(user_id, full_name)

    async def add_vehicle(self, user_id: int, connector_type: ConnectorType, max_power_kw: float) -> Vehicle:
        return await self._repository.add_vehicle(user_id, connector_type, max_power_kw)

    async def list_vehicles(self, user_id: int) -> list[Vehicle]:
        return await self._repository.list_vehicles(user_id)

    async def get_vehicle(self, user_id: int, vehicle_id: int) -> Vehicle:
        return await self._repository.get_vehicle(user_id, vehicle_id)
