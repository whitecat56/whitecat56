"""Redis client factory and typed cache helpers."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from redis.asyncio import Redis

from app.core.config import get_settings

redis: Redis = Redis.from_url(get_settings().redis_url, decode_responses=True)


@asynccontextmanager
async def redis_lifespan() -> AsyncIterator[Redis]:
    """Yield the shared Redis client and close it on application shutdown."""
    try:
        yield redis
    finally:
        await redis.aclose()
