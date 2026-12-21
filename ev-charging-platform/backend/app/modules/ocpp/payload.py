"""Đọc các trường của bản tin OCPP; sai hoặc thiếu thì ném InvalidPayloadError (không dùng KeyError/ValueError trần)."""
from collections.abc import Callable
from datetime import datetime
from typing import Any

_MISSING = object()


class InvalidPayloadError(Exception):
    """Nội dung bản tin thiếu trường hoặc sai kiểu."""


def _as_str(value: Any) -> str:
    if not isinstance(value, str):
        raise ValueError("không phải chuỗi")
    return value


def _as_list(value: Any) -> list:
    if not isinstance(value, list):
        raise ValueError("không phải danh sách")
    return value


def _as_int_or_none(value: Any) -> int | None:
    return None if value is None else int(value)


def _read(data: Any, name: str, convert: Callable[[Any], Any], default: Any = _MISSING) -> Any:
    try:
        value = data[name]
    except KeyError:
        if default is _MISSING:
            raise InvalidPayloadError(f"Thiếu trường {name}") from None
        return default
    except TypeError as error:
        raise InvalidPayloadError(f"Không đọc được trường {name}: dữ liệu không phải đối tượng") from error
    try:
        return convert(value)
    except (TypeError, ValueError) as error:
        raise InvalidPayloadError(f"Giá trị không hợp lệ ở trường {name}: {value!r}") from error


def str_field(data: Any, name: str, default: Any = _MISSING) -> str:
    return _read(data, name, _as_str, default)


def int_field(data: Any, name: str) -> int:
    return _read(data, name, int)


def float_field(data: Any, name: str) -> float:
    return _read(data, name, float)


def time_field(data: Any, name: str) -> datetime:
    return _read(data, name, datetime.fromisoformat)


def list_field(data: Any, name: str) -> list:
    return _read(data, name, _as_list)


def optional_int_field(data: Any, name: str) -> int | None:
    return _read(data, name, _as_int_or_none, default=None)
