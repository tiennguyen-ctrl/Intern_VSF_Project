from collections.abc import Awaitable, Callable
from datetime import datetime, timezone

from app.config import settings
from app.modules.ocpp.services import OcppServices
from app.modules.session.models import MeterSample, NewSession, SessionStop

Handler = Callable[[OcppServices, str, dict], Awaitable[dict]]

STATUS_ACCEPTED = "Accepted"
DEFAULT_MEASURAND = "Energy.Active.Import.Register"
DEFAULT_UNIT = "Wh"
DEFAULT_STOP_REASON = "Local"
ID_TAG_ACCEPTED = {"idTagInfo": {"status": STATUS_ACCEPTED}}


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


async def boot_notification(services: OcppServices, charge_point_id: str, payload: dict) -> dict:
    await services.device.record_boot(
        charge_point_id, payload["chargePointVendor"], payload["chargePointModel"]
    )
    return {
        "status": STATUS_ACCEPTED,
        "currentTime": _utc_now_iso(),
        "interval": settings.heartbeat_interval_seconds,
    }


async def heartbeat(services: OcppServices, charge_point_id: str, payload: dict) -> dict:
    await services.device.record_heartbeat(charge_point_id)
    return {"currentTime": _utc_now_iso()}


async def status_notification(services: OcppServices, charge_point_id: str, payload: dict) -> dict:
    await services.device.record_connector_status(
        charge_point_id, int(payload["connectorId"]), payload["status"], payload["errorCode"]
    )
    return {}


# [TODO] Chưa kiểm tra idTag với tài khoản người dùng (nhánh 9); tạm chấp nhận mọi idTag.
async def start_transaction(services: OcppServices, charge_point_id: str, payload: dict) -> dict:
    transaction_id = await services.session.start(NewSession(
        charge_point_id=charge_point_id,
        connector_id=int(payload["connectorId"]),
        id_tag=payload["idTag"],
        meter_start=int(payload["meterStart"]),
        started_at=datetime.fromisoformat(payload["timestamp"]),
    ))
    return {"transactionId": transaction_id, **ID_TAG_ACCEPTED}


async def stop_transaction(services: OcppServices, charge_point_id: str, payload: dict) -> dict:
    await services.session.stop(SessionStop(
        charge_point_id=charge_point_id,
        transaction_id=int(payload["transactionId"]),
        meter_stop=int(payload["meterStop"]),
        stopped_at=datetime.fromisoformat(payload["timestamp"]),
        reason=payload.get("reason", DEFAULT_STOP_REASON),
    ))
    return ID_TAG_ACCEPTED


def _to_samples(meter_value: dict) -> list[MeterSample]:
    time = datetime.fromisoformat(meter_value["timestamp"])
    return [
        MeterSample(
            time,
            sampled.get("measurand", DEFAULT_MEASURAND),
            float(sampled["value"]),
            sampled.get("unit", DEFAULT_UNIT),
        )
        for sampled in meter_value["sampledValue"]
    ]


async def meter_values(services: OcppServices, charge_point_id: str, payload: dict) -> dict:
    samples = [sample for item in payload["meterValue"] for sample in _to_samples(item)]
    transaction_id = payload.get("transactionId")
    await services.session.record_meter_values(
        charge_point_id,
        int(payload["connectorId"]),
        None if transaction_id is None else int(transaction_id),
        samples,
    )
    return {}


# Thêm bản tin mới bằng cách thêm một mục vào đây.
HANDLERS: dict[str, Handler] = {
    "BootNotification": boot_notification,
    "Heartbeat": heartbeat,
    "StatusNotification": status_notification,
    "StartTransaction": start_transaction,
    "StopTransaction": stop_transaction,
    "MeterValues": meter_values,
}
