from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.dependencies import get_account_service
from app.modules.account.errors import InvalidTokenError
from app.modules.account.models import ROLE_ADMIN, User
from app.modules.account.service import AccountService

_bearer = HTTPBearer(auto_error=False)


async def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer),
    accounts: AccountService = Depends(get_account_service),
) -> User:
    if credentials is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Cần đăng nhập", headers={"WWW-Authenticate": "Bearer"})
    try:
        return await accounts.user_from_token(credentials.credentials)
    except InvalidTokenError:
        raise HTTPException(
            status.HTTP_401_UNAUTHORIZED, "Token không hợp lệ hoặc đã hết hạn", headers={"WWW-Authenticate": "Bearer"}
        )


async def require_admin(user: User = Depends(get_current_user)) -> User:
    if user.role != ROLE_ADMIN:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Cần quyền quản trị")
    return user
