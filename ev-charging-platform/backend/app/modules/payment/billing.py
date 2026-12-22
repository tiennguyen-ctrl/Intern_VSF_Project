import logging
from typing import Protocol

from app.modules.account.errors import UserNotFoundError
from app.modules.account.models import User
from app.modules.ledger.models import TransferKind
from app.modules.payment.penalty import OrderCreator
from app.modules.payment.tariff import TariffPolicy
from app.modules.session.models import ChargingSession

logger = logging.getLogger(__name__)


class UserLookup(Protocol):
    """Phần của dịch vụ tài khoản mà việc tính tiền cần: tìm chủ của một `idTag`."""

    async def user_by_id_tag(self, id_tag: str) -> User: ...


class ChargeBiller:
    """Người nghe sự kiện phiên sạc (xem `SessionListener`): phiên dừng thì tạo đơn phí sạc cho chủ của `idTag`.

    Khóa nguồn là mã phiên nên một phiên chỉ có một đơn dù trụ gửi lại StopTransaction.
    """

    def __init__(self, users: UserLookup, orders: OrderCreator, tariff: TariffPolicy) -> None:
        self._users = users
        self._orders = orders
        self._tariff = tariff

    async def on_session_stopped(self, session: ChargingSession) -> None:
        if session.energy_wh < 0:
            logger.warning("Phiên sạc %s có số đo lùi (%s Wh) nên không tính tiền", session.transaction_id,
                           session.energy_wh)
            return
        fee = self._tariff.fee_for(session.energy_wh)
        if fee == 0:
            return
        try:
            user = await self._users.user_by_id_tag(session.id_tag)
        except UserNotFoundError:  # khách vãng lai: không biết ai trả nên không tạo đơn
            logger.info("Phiên sạc %s của idTag %r không thuộc tài khoản nào nên không tạo đơn",
                        session.transaction_id, session.id_tag)
            return
        await self._orders.create_order(user.id, TransferKind.CHARGE, fee, f"session:{session.transaction_id}")
