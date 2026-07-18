"""Redis-backed anti-spam middleware."""

from collections.abc import Awaitable, Callable
from typing import Any

from aiogram import BaseMiddleware
from aiogram.types import CallbackQuery, Message, TelegramObject
from redis.asyncio import Redis


class ThrottlingMiddleware(BaseMiddleware):
    """Limit how often a user may trigger bot actions."""

    def __init__(self, redis: Redis, ttl_seconds: int = 2) -> None:
        self.redis = redis
        self.ttl_seconds = ttl_seconds

    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        user = getattr(event, "from_user", None)
        if not user:
            return await handler(event, data)
        key = f"antispam:{user.id}"
        is_first = await self.redis.set(key, "1", ex=self.ttl_seconds, nx=True)
        if not is_first:
            if isinstance(event, CallbackQuery):
                await event.answer("⏳ Подождите несколько секунд.", show_alert=False)
            elif isinstance(event, Message):
                await event.answer("⏳ Подождите несколько секунд.")
            return None
        return await handler(event, data)
