from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.modules.account.dependencies import get_account_service
from app.modules.account.errors import InvalidTokenError
from app.modules.account.models import ROLE_ADMIN, User
from app.modules.account.service import AccountService

_bearer = HTTPBearer(auto_error=False)

NOT_LOGGED_IN = (
    "Bạn chưa đăng nhập. Hãy đăng nhập (POST /auth/login) "
    "rồi gửi kèm header Authorization: Bearer <token>."
)
SESSION_EXPIRED = (
    "Phiên đăng nhập không hợp lệ hoặc đã hết hạn. "
    "Hãy đăng nhập lại (POST /auth/login) để lấy token mới."
)
NOT_ADMIN = (
    "Tài khoản của bạn không có quyền quản trị nên không dùng được chức năng này. "
    "Hãy đăng nhập bằng tài khoản quản trị (POST /auth/login)."
)


async def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer),
    accounts: AccountService = Depends(get_account_service),
) -> User:
    if credentials is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, NOT_LOGGED_IN, headers={"WWW-Authenticate": "Bearer"})
    try:
        return await accounts.user_from_token(credentials.credentials)
    except InvalidTokenError as error:
        raise HTTPException(
            status.HTTP_401_UNAUTHORIZED, SESSION_EXPIRED, headers={"WWW-Authenticate": "Bearer"}
        ) from error


async def require_admin(user: User = Depends(get_current_user)) -> User:
    if user.role != ROLE_ADMIN:
        raise HTTPException(status.HTTP_403_FORBIDDEN, NOT_ADMIN)
    return user
