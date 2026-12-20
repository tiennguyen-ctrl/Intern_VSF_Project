import hashlib
import hmac
from datetime import datetime, timezone

from app.modules.device.errors import AuthenticationFailedError, ChargePointNotFoundError
from app.modules.device.models import ChargePointRegistration, ConnectorStatus, NewChargePoint
from app.modules.device.repository import ChargePointRepository


def _hash_key(auth_key: str) -> str:
    return hashlib.sha256(auth_key.encode("utf-8")).hexdigest()


def _now() -> datetime:
    return datetime.now(timezone.utc)


class DeviceService:
    def __init__(self, repository: ChargePointRepository) -> None:
        self._repository = repository

    async def register(self, registration: ChargePointRegistration) -> None:
        await self._repository.add(
            NewChargePoint(
                registration.id,
                _hash_key(registration.auth_key),
                registration.latitude,
                registration.longitude,
                registration.connectors,
            )
        )

    async def authenticate(self, charge_point_id: str, auth_key: str) -> None:
        try:
            stored_hash = await self._repository.get_auth_key_hash(charge_point_id)
        except ChargePointNotFoundError as error:
            raise AuthenticationFailedError(charge_point_id) from error
        if not hmac.compare_digest(stored_hash, _hash_key(auth_key)):
            raise AuthenticationFailedError(charge_point_id)

    async def mark_online(self, charge_point_id: str) -> None:
        await self._repository.set_connection(charge_point_id, True, _now())

    async def mark_offline(self, charge_point_id: str) -> None:
        await self._repository.set_connection(charge_point_id, False, _now())

    async def mark_all_offline(self) -> None:
        """Dùng khi server khởi động: chưa có kết nối nào còn mở."""
        await self._repository.set_all_offline()

    async def record_heartbeat(self, charge_point_id: str) -> None:
        await self._repository.touch(charge_point_id, _now())

    async def record_boot(self, charge_point_id: str, vendor: str, model: str) -> None:
        await self._repository.save_boot_info(charge_point_id, vendor, model)
        await self._repository.touch(charge_point_id, _now())

    async def record_connector_status(
        self, charge_point_id: str, connector_id: int, status: str, error_code: str
    ) -> None:
        await self._repository.save_connector_status(
            ConnectorStatus(charge_point_id, connector_id, status, error_code, _now())
        )

    async def list_charge_points(self) -> list[dict]:
        return await self._repository.list_all()
