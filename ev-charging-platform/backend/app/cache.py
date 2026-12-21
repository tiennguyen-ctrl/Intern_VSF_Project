from redis import asyncio as aioredis


async def create_redis(redis_url: str) -> aioredis.Redis:
    client = aioredis.from_url(redis_url, decode_responses=True)
    await client.ping()  # lỗi ngay khi khởi động nếu không nối được Redis
    return client
