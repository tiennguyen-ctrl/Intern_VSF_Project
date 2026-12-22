import dataclasses

from app.modules.account.errors import DuplicateEmailError, UserNotFoundError
from app.modules.account.models import User


class InMemoryAccountRepository:
    def __init__(self) -> None:
        self.users: dict[int, User] = {}

    async def add_user(self, email: str, password_hash: str, full_name: str, role: str) -> User:
        if any(u.email == email for u in self.users.values()):
            raise DuplicateEmailError(email)
        user_id = len(self.users) + 1
        user = User(user_id, email, full_name, role, password_hash, f"U{user_id}")
        self.users[user.id] = user
        return user

    async def get_user(self, user_id: int) -> User:
        try:
            return self.users[user_id]
        except KeyError as error:
            raise UserNotFoundError(user_id) from error

    async def get_user_by_email(self, email: str) -> User:
        for user in self.users.values():
            if user.email == email:
                return user
        raise UserNotFoundError(email)

    async def get_user_by_id_tag(self, id_tag: str) -> User:
        for user in self.users.values():
            if user.id_tag == id_tag:
                return user
        raise UserNotFoundError(id_tag)

    async def update_full_name(self, user_id: int, full_name: str) -> User:
        user = await self.get_user(user_id)
        updated = dataclasses.replace(user, full_name=full_name)
        self.users[user_id] = updated
        return updated
