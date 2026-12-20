import re

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field, field_validator

from app.auth import get_current_user
from app.dependencies import get_account_service
from app.modules.account.errors import DuplicateEmailError, InvalidCredentialsError
from app.modules.account.models import User, Vehicle
from app.modules.account.service import AccountService
from app.modules.device.models import ConnectorType

router = APIRouter(tags=["account"])

_EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def _valid_email(value: str) -> str:
    if not _EMAIL.match(value):
        raise ValueError("Email không hợp lệ")
    return value


class Credentials(BaseModel):
    email: str
    password: str = Field(min_length=8)

    _check_email = field_validator("email")(_valid_email)


class Registration(Credentials):
    full_name: str = Field(min_length=1, max_length=100)


class ProfileUpdate(BaseModel):
    full_name: str = Field(min_length=1, max_length=100)


class VehicleBody(BaseModel):
    connector_type: ConnectorType
    max_power_kw: float = Field(gt=0)


def _user_view(user: User) -> dict:
    return {"id": user.id, "email": user.email, "full_name": user.full_name, "role": user.role}


def _vehicle_view(vehicle: Vehicle) -> dict:
    return {
        "id": vehicle.id,
        "connector_type": vehicle.connector_type,
        "max_power_kw": vehicle.max_power_kw,
    }


@router.post("/auth/register", status_code=status.HTTP_201_CREATED)
async def register(body: Registration, accounts: AccountService = Depends(get_account_service)):
    try:
        user = await accounts.register(body.email, body.password, body.full_name)
    except DuplicateEmailError:
        raise HTTPException(status.HTTP_409_CONFLICT, "Email đã được đăng ký")
    return _user_view(user)


@router.post("/auth/login")
async def login(body: Credentials, accounts: AccountService = Depends(get_account_service)):
    try:
        token = await accounts.login(body.email, body.password)
    except InvalidCredentialsError:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Sai email hoặc mật khẩu")
    return {"access_token": token, "token_type": "bearer"}


@router.get("/me")
async def read_profile(user: User = Depends(get_current_user)):
    return _user_view(user)


@router.patch("/me")
async def update_profile(
    body: ProfileUpdate,
    user: User = Depends(get_current_user),
    accounts: AccountService = Depends(get_account_service),
):
    return _user_view(await accounts.update_full_name(user.id, body.full_name))


@router.get("/me/vehicles")
async def list_vehicles(
    user: User = Depends(get_current_user), accounts: AccountService = Depends(get_account_service)
):
    return [_vehicle_view(v) for v in await accounts.list_vehicles(user.id)]


@router.post("/me/vehicles", status_code=status.HTTP_201_CREATED)
async def add_vehicle(
    body: VehicleBody,
    user: User = Depends(get_current_user),
    accounts: AccountService = Depends(get_account_service),
):
    vehicle = await accounts.add_vehicle(user.id, body.connector_type, body.max_power_kw)
    return _vehicle_view(vehicle)
