from datetime import datetime, timedelta, timezone

import jwt

from app.modules.account.errors import InvalidTokenError

ALGORITHM = "HS256"


class TokenIssuer:
    def __init__(self, secret: str, ttl_minutes: int) -> None:
        self._secret = secret
        self._ttl = timedelta(minutes=ttl_minutes)

    def issue(self, user_id: int) -> str:
        expires = datetime.now(timezone.utc) + self._ttl
        return jwt.encode({"sub": str(user_id), "exp": expires}, self._secret, algorithm=ALGORITHM)

    def user_id_from(self, token: str) -> int:
        try:
            payload = jwt.decode(token, self._secret, algorithms=[ALGORITHM], options={"require": ["exp", "sub"]})
            return int(payload["sub"])
        except (jwt.PyJWTError, ValueError) as error:
            raise InvalidTokenError() from error
