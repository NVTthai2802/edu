import time
from collections import defaultdict, deque
from typing import Callable

from fastapi import Depends, HTTPException, Request, status
from redis.asyncio import Redis

from app.core.config import get_settings

_redis_client: Redis | None = None
_memory_windows: dict[str, deque[float]] = defaultdict(deque)


async def get_redis() -> Redis | None:
    global _redis_client
    settings = get_settings()
    if _redis_client is None:
        try:
            _redis_client = Redis.from_url(settings.redis_url, decode_responses=True)
        except Exception:
            return None
    return _redis_client


async def close_redis() -> None:
    global _redis_client
    if _redis_client is not None:
        await _redis_client.aclose()
        _redis_client = None


async def check_rate_limit(key: str, limit: int, window_seconds: int) -> None:
    now = time.time()
    redis = await get_redis()
    if redis is not None:
        try:
            pipe = redis.pipeline()
            window_start = now - window_seconds
            pipe.zremrangebyscore(key, 0, window_start)
            pipe.zadd(key, {f"{now}": now})
            pipe.zcard(key)
            pipe.expire(key, window_seconds)
            results = await pipe.execute()
            count = int(results[2])
            if count > limit:
                raise HTTPException(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    detail="Quá nhiều yêu cầu trong thời gian ngắn. Vui lòng thử lại sau.",
                )
            return
        except HTTPException:
            raise
        except Exception:
            pass

    dq = _memory_windows[key]
    cutoff = now - window_seconds
    while dq and dq[0] < cutoff:
        dq.popleft()
    dq.append(now)
    if len(dq) > limit:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Quá nhiều yêu cầu trong thời gian ngắn. Vui lòng thử lại sau.",
        )


def rate_limiter(scope: str, limit: int = 60, window_seconds: int = 60) -> Callable:
    async def dependency(request: Request) -> None:
        ip = request.client.host if request.client else "unknown"
        await check_rate_limit(f"rl:{scope}:{ip}", limit=limit, window_seconds=window_seconds)

    return Depends(dependency)
