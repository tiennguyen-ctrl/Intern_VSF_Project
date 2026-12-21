import re

from fastapi import APIRouter, Depends, status
from pydantic import BaseModel, Field, field_validator

from app.auth import get_current_user
from app.dependencies import get_account_service
from app.modules.account.models import User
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


class UserOut(BaseModel):
    id: int
    email: str
    full_name: str
    role: str
    id_tag: str


class VehicleOut(BaseModel):
    id: int
    connector_type: ConnectorType
    max_power_kw: float


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"


@router.post("/auth/register", status_code=status.HTTP_201_CREATED, response_model=UserOut)
async def register(body: Registration, accounts: AccountService = Depends(get_account_service)):
    return await accounts.register(body.email, body.password, body.full_name)


@router.post("/auth/login", response_model=TokenOut)
async def login(body: Credentials, accounts: AccountService = Depends(get_account_service)):
    return TokenOut(access_token=await accounts.login(body.email, body.password))


@router.get("/me", response_model=UserOut)
async def read_profile(user: User = Depends(get_current_user)):
    return user


@router.patch("/me", response_model=UserOut)
async def update_profile(
    body: ProfileUpdate,
    user: User = Depends(get_current_user),
    accounts: AccountService = Depends(get_account_service),
):
    return await accounts.update_full_name(user.id, body.full_name)


@router.get("/me/vehicles", response_model=list[VehicleOut])
async def list_vehicles(
    user: User = Depends(get_current_user), accounts: AccountService = Depends(get_account_service)
):
    return await accounts.list_vehicles(user.id)


@router.post("/me/vehicles", status_code=status.HTTP_201_CREATED, response_model=VehicleOut)
async def add_vehicle(
    body: VehicleBody,
    user: User = Depends(get_current_user),
    accounts: AccountService = Depends(get_account_service),
):
    return await accounts.add_vehicle(user.id, body.connector_type, body.max_power_kw)
