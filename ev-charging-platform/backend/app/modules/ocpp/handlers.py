from collections.abc import Awaitable, Callable
from app.clock import utc_now
from app.modules.ocpp.payload import (
    float_field,
    int_field,
    list_field,
    optional_int_field,
    str_field,
    time_field,
)
from app.modules.ocpp.services import OcppServices
from app.modules.session.models import MeterSample, NewSession, SessionStop

Handler = Callable[[OcppServices, str, dict], Awaitable[dict]]

STATUS_ACCEPTED = "Accepted"
DEFAULT_MEASURAND = "Energy.Active.Import.Register"
DEFAULT_UNIT = "Wh"
DEFAULT_STOP_REASON = "Local"
STATUS_BLOCKED = "Blocked"
NO_TRANSACTION = 0  # OCPP vẫn yêu cầu có transactionId khi từ chối bắt đầu sạc
ID_TAG_ACCEPTED = {"idTagInfo": {"status": STATUS_ACCEPTED}}
ID_TAG_BLOCKED = {"idTagInfo": {"status": STATUS_BLOCKED}}


def _utc_now_iso() -> str:
    return utc_now().isoformat()


async def boot_notification(services: OcppServices, charge_point_id: str, payload: dict) -> dict:
    await services.device.record_boot(
        charge_point_id, str_field(payload, "chargePointVendor"), str_field(payload, "chargePointModel")
    )
    return {
        "status": STATUS_ACCEPTED,
        "currentTime": _utc_now_iso(),
        "interval": services.heartbeat_interval_seconds,
    }


async def heartbeat(services: OcppServices, charge_point_id: str, payload: dict) -> dict:
    await services.device.record_heartbeat(charge_point_id)
    return {"currentTime": _utc_now_iso()}


async def status_notification(services: OcppServices, charge_point_id: str, payload: dict) -> dict:
    await services.device.record_connector_status(
        charge_point_id, int_field(payload, "connectorId"), str_field(payload, "status"),
        str_field(payload, "errorCode"),
    )
    return {}


async def start_transaction(services: OcppServices, charge_point_id: str, payload: dict) -> dict:
    # Đọc hết dữ liệu trước: bản tin sai định dạng phải bị từ chối trước khi đụng tới giữ chỗ.
    session = NewSession(
        charge_point_id=charge_point_id,
        connector_id=int_field(payload, "connectorId"),
        id_tag=str_field(payload, "idTag"),
        meter_start=int_field(payload, "meterStart"),
        started_at=time_field(payload, "timestamp"),
    )
    if not await services.authorizer.authorize(session.id_tag, charge_point_id, session.connector_id):
        return {"transactionId": NO_TRANSACTION, **ID_TAG_BLOCKED}
    return {"transactionId": await services.session.start(session), **ID_TAG_ACCEPTED}


async def stop_transaction(services: OcppServices, charge_point_id: str, payload: dict) -> dict:
    await services.session.stop(SessionStop(
        charge_point_id=charge_point_id,
        transaction_id=int_field(payload, "transactionId"),
        meter_stop=int_field(payload, "meterStop"),
        stopped_at=time_field(payload, "timestamp"),
        reason=str_field(payload, "reason", DEFAULT_STOP_REASON),
    ))
    return ID_TAG_ACCEPTED


def _to_samples(meter_value: dict) -> list[MeterSample]:
    time = time_field(meter_value, "timestamp")
    return [
        MeterSample(
            time,
            str_field(sampled, "measurand", DEFAULT_MEASURAND),
            float_field(sampled, "value"),
            str_field(sampled, "unit", DEFAULT_UNIT),
        )
        for sampled in list_field(meter_value, "sampledValue")
    ]


async def meter_values(services: OcppServices, charge_point_id: str, payload: dict) -> dict:
    samples = [sample for item in list_field(payload, "meterValue") for sample in _to_samples(item)]
    await services.session.record_meter_values(
        charge_point_id,
        int_field(payload, "connectorId"),
        optional_int_field(payload, "transactionId"),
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
