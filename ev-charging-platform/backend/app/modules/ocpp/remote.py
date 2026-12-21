import logging

from app.modules.ocpp.connections import CommandRejectedError, ConnectionRegistry

logger = logging.getLogger(__name__)


class RemoteCommands:
    """Lệnh từ server xuống trụ (RemoteStartTransaction, RemoteStopTransaction)."""

    def __init__(self, registry: ConnectionRegistry, timeout_seconds: float) -> None:
        self._registry = registry
        self._timeout_seconds = timeout_seconds

    async def start(self, charge_point_id: str, id_tag: str, connector_id: int | None) -> str:
        payload: dict = {"idTag": id_tag}
        if connector_id is not None:
            payload["connectorId"] = connector_id
        return await self._send(charge_point_id, "RemoteStartTransaction", payload)

    async def stop(self, charge_point_id: str, transaction_id: int) -> str:
        return await self._send(charge_point_id, "RemoteStopTransaction", {"transactionId": transaction_id})

    async def _send(self, charge_point_id: str, action: str, payload: dict) -> str:
        connection = self._registry.get(charge_point_id)
        logger.info("Gửi lệnh %s tới trụ %r", action, charge_point_id)
        result = await connection.call(action, payload, self._timeout_seconds)
        if "status" not in result:
            logger.warning("Trụ %r trả lời %s thiếu trường status", charge_point_id, action)
            raise CommandRejectedError("FormationViolation", "Phản hồi của trụ thiếu trường status")
        return result["status"]
