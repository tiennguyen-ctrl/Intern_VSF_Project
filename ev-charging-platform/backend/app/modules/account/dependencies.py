import asyncpg
from starlette.requests import HTTPConnection

from app.config import settings
from app.modules.account.repository import PostgresAccountRepository
from app.modules.account.service import AccountService
from app.modules.account.tokens import TokenIssuer


def build_account_service(pool: asyncpg.Pool) -> AccountService:
    tokens = TokenIssuer(settings.jwt_secret, settings.jwt_expire_minutes)
    return AccountService(PostgresAccountRepository(pool), tokens)


def get_account_service(connection: HTTPConnection) -> AccountService:
    return build_account_service(connection.app.state.pool)
