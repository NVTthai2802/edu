from datetime import datetime, timedelta, timezone
import json
import time
from typing import Any
import uuid

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.rate_limit import get_redis
from app.db.base import utcnow
from app.modules.ai.models import AIContentCache, AIUsageLog
from app.modules.ai.providers.base import AIProvider, ProviderResult
from app.modules.ai.providers.fallback import DeterministicFallbackProvider
from app.modules.ai.providers.gemini import GeminiProvider
from app.modules.ai.providers.openai_compat import OpenAICompatibleLocalProvider


def get_ai_provider() -> AIProvider:
    settings = get_settings()
    if settings.ai_provider == "openai_compatible":
        return OpenAICompatibleLocalProvider()
    if settings.ai_provider == "fallback":
        return DeterministicFallbackProvider()
    return GeminiProvider()


async def check_daily_quota(
    db: AsyncSession,
    *,
    user_id: uuid.UUID,
    feature_type: str,
) -> tuple[bool, int, int]:
    settings = get_settings()
    limit = (
        settings.ai_quota_vision_daily
        if feature_type == "notebook_vision"
        else settings.ai_quota_copilot_daily
    )
    day_start = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
    used = (
        await db.execute(
            select(func.count(AIUsageLog.id)).where(
                AIUsageLog.user_id == user_id,
                AIUsageLog.feature_type == feature_type,
                AIUsageLog.cache_hit.is_(False),
                AIUsageLog.created_at >= day_start,
            )
        )
    ).scalar_one()
    return int(used) < limit, int(used), limit


async def get_cached_content(db: AsyncSession, cache_key: str) -> dict[str, Any] | None:
    redis = await get_redis()
    if redis is not None:
        try:
            raw = await redis.get(f"ai_cache:{cache_key}")
            if raw:
                return json.loads(raw)
        except Exception:
            pass

    row = (
        await db.execute(
            select(AIContentCache).where(
                AIContentCache.cache_key == cache_key,
                AIContentCache.expires_at > utcnow(),
            )
        )
    ).scalar_one_or_none()
    if row is not None:
        return row.response_json
    return None


async def set_cached_content(
    db: AsyncSession,
    *,
    cache_key: str,
    response_json: dict[str, Any],
    lesson_id: uuid.UUID | None = None,
    file_sha256: str | None = None,
    template_type: str | None = None,
) -> None:
    settings = get_settings()
    redis = await get_redis()
    if redis is not None:
        try:
            await redis.setex(
                f"ai_cache:{cache_key}",
                settings.ai_cache_ttl_seconds,
                json.dumps(response_json, ensure_ascii=False),
            )
        except Exception:
            pass

    expires_at = utcnow() + timedelta(seconds=settings.ai_cache_ttl_seconds)
    existing = (
        await db.execute(select(AIContentCache).where(AIContentCache.cache_key == cache_key))
    ).scalar_one_or_none()
    if existing:
        existing.response_json = response_json
        existing.expires_at = expires_at
    else:
        db.add(
            AIContentCache(
                cache_key=cache_key,
                lesson_id=lesson_id,
                file_sha256=file_sha256,
                template_type=template_type,
                response_json=response_json,
                expires_at=expires_at,
            )
        )


async def run_with_quota_and_cache(
    db: AsyncSession,
    *,
    user_id: uuid.UUID,
    feature_type: str,
    cache_key: str | None,
    lesson_id: uuid.UUID | None = None,
    file_sha256: str | None = None,
    template_type: str | None = None,
    system_prompt: str = "",
    user_prompt: str = "",
    schema_hint: str = "",
    vision_image_b64: str | None = None,
) -> tuple[dict[str, Any], bool, str]:
    t0 = time.perf_counter()

    if cache_key:
        cached = await get_cached_content(db, cache_key)
        if cached is not None:
            db.add(
                AIUsageLog(
                    user_id=user_id,
                    feature_type=feature_type,
                    provider="cache",
                    model_name="redis-pg-cache",
                    cache_hit=True,
                    latency_ms=max(1, int((time.perf_counter() - t0) * 1000)),
                )
            )
            await db.flush()
            return cached, True, "cache"

    allowed, _, _ = await check_daily_quota(db, user_id=user_id, feature_type=feature_type)
    provider: AIProvider = get_ai_provider() if allowed else DeterministicFallbackProvider()

    if vision_image_b64 is not None:
        result: ProviderResult = await provider.extract_vision_json(
            instruction=user_prompt,
            image_base64=vision_image_b64,
        )
    else:
        result = await provider.generate_structured_json(
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            schema_hint=schema_hint,
        )

    latency = max(1, int((time.perf_counter() - t0) * 1000))
    db.add(
        AIUsageLog(
            user_id=user_id,
            feature_type=feature_type,
            provider=result.provider if allowed else "quota_fallback",
            model_name=result.model_name,
            cache_hit=False,
            input_tokens=result.input_tokens,
            output_tokens=result.output_tokens,
            latency_ms=latency,
        )
    )
    if cache_key:
        await set_cached_content(
            db,
            cache_key=cache_key,
            response_json=result.data,
            lesson_id=lesson_id,
            file_sha256=file_sha256,
            template_type=template_type,
        )
    await db.flush()
    return result.data, False, result.provider if allowed else "quota_fallback"
