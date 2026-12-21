import logging
from typing import Protocol

from app.modules.account.errors import UserNotFoundError
from app.modules.account.models import User
from app.modules.reservation.errors import ConnectorReservedError, InvalidReservationStateError

logger = logging.getLogger(__name__)


class UserDirectory(Protocol):
    """Phần của dịch vụ tài khoản mà việc kiểm tra bắt đầu sạc cần."""

    async def user_by_id_tag(self, id_tag: str) -> User: ...


class ConnectorClaims(Protocol):
    """Phần của dịch vụ giữ chỗ mà việc kiểm tra bắt đầu sạc cần."""

    async def claim_connector(self, user_id: int, charge_point_id: str, connector_id: int) -> None: ...
    async def ensure_open_to_guests(self, charge_point_id: str, connector_id: int) -> None: ...


class StartAuthorizer:
    """Quyết định một `idTag` có được bắt đầu sạc trên đầu sạc này không (đối chiếu với giữ chỗ)."""

    def __init__(self, accounts: UserDirectory, reservations: ConnectorClaims) -> None:
        self._accounts = accounts
        self._reservations = reservations

    async def authorize(self, id_tag: str, charge_point_id: str, connector_id: int) -> bool:
        try:
            await self._check(id_tag, charge_point_id, connector_id)
        except (ConnectorReservedError, InvalidReservationStateError) as refusal:
            logger.warning("Từ chối idTag %r bắt đầu sạc ở %r/%r: %s", id_tag, charge_point_id, connector_id, refusal)
            return False
        return True

    async def _check(self, id_tag: str, charge_point_id: str, connector_id: int) -> None:
        try:
            user = await self._accounts.user_by_id_tag(id_tag)
        except UserNotFoundError:  # mã không thuộc tài khoản nào: sạc như khách vãng lai
            await self._reservations.ensure_open_to_guests(charge_point_id, connector_id)
        else:
            await self._reservations.claim_connector(user.id, charge_point_id, connector_id)
