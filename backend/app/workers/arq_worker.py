"""ARQ Async Worker for AI Copilot jobs, Weekly BKT plans & Notification fanout."""
import uuid

from arq.connections import RedisSettings

from app.core.config import get_settings
from app.db.session import get_session_factory
from app.modules.ai.models import AIJob
from app.modules.ai.providers.quota_guard import run_with_quota_and_cache
from app.modules.curriculum.models import Activity, KnowledgeComponent, LessonPlan, TextbookLesson


async def execute_ai_job(job_id_str: str) -> None:
    factory = get_session_factory()
    async with factory() as db:
        job = await db.get(AIJob, uuid.UUID(job_id_str))
        if job is None:
            return
        job.status = "running"
        await db.commit()

        try:
            payload = job.payload_json or {}
            if job.job_type == "generate_lesson_plan":
                lesson_id = uuid.UUID(payload["lesson_id"]) if payload.get("lesson_id") else None
                lesson = await db.get(TextbookLesson, lesson_id) if lesson_id else None
                source_text = str(payload.get("source_text") or "")
                file_sha = payload.get("file_sha256")
                lesson_title = lesson.title if lesson else str(payload.get("title") or "Bài học mới")

                cache_key = f"lp:{lesson_id or 'custom'}:{file_sha or 'text'}:{lesson_title[:30]}"
                data, cache_hit, provider_used = await run_with_quota_and_cache(
                    db,
                    user_id=job.user_id,
                    feature_type="lesson_plan",
                    cache_key=cache_key,
                    lesson_id=lesson_id,
                    file_sha256=file_sha,
                    template_type="cv2345",
                    system_prompt="Bạn là chuyên gia sư phạm Tiểu học Việt Nam theo Công văn 2345 và CT GDPT 2018.",
                    user_prompt=f"Soạn giáo án CV 2345 cho bài: {lesson_title}.\nNội dung SGK trích xuất:\n{source_text[:3500]}",
                    schema_hint="{title, yeu_cau_can_dat, do_dung_day_hoc, hoat_dong: [{ten, muc_tieu, cach_tien_hanh}], goi_y_camera_ai}",
                )

                # Persist draft LessonPlan if teacher staff_id provided
                plan_id = None
                if payload.get("staff_id"):
                    plan = LessonPlan(
                        teacher_id=uuid.UUID(payload["staff_id"]),
                        textbook_lesson_id=lesson_id,
                        title=data.get("title", f"Giáo án: {lesson_title}"),
                        cv2345_sections_json=data,
                        ai_generated=True,
                        review_status="draft",
                    )
                    db.add(plan)
                    await db.flush()
                    plan_id = str(plan.id)

                job.result_json = {
                    "lesson_plan_id": plan_id,
                    "sections": data,
                    "cache_hit": cache_hit,
                    "provider": provider_used,
                }
                job.status = "completed"

            elif job.job_type == "generate_activities":
                kc_id = uuid.UUID(payload["kc_id"])
                lesson_id = uuid.UUID(payload["lesson_id"]) if payload.get("lesson_id") else None
                kc = await db.get(KnowledgeComponent, kc_id)
                source_text = str(payload.get("source_text") or "")
                file_sha = payload.get("file_sha256")
                template_type = str(payload.get("template_type") or "multiple_choice")

                cache_key = f"act:{lesson_id or kc_id}:{file_sha or 'none'}:{template_type}"
                data, cache_hit, provider_used = await run_with_quota_and_cache(
                    db,
                    user_id=job.user_id,
                    feature_type="activity_gen",
                    cache_key=cache_key,
                    lesson_id=lesson_id,
                    file_sha256=file_sha,
                    template_type=template_type,
                    system_prompt="Bạn là trợ lý soạn bài tập tương tác Tiểu học thân thiện, không ảo giác toán học.",
                    user_prompt=(
                        f"Sinh 2 bài tập mẫu '{template_type}' cho YCCĐ: {kc.title if kc else 'Toán Tiểu học'}.\n"
                        f"Tư liệu SGK:\n{source_text[:2500]}"
                    ),
                    schema_hint="{activities: [{title, template_type, difficulty_level, payload_json}]}",
                )

                created_ids: list[str] = []
                for item in data.get("activities", []):
                    act = Activity(
                        kc_id=kc_id,
                        textbook_lesson_id=lesson_id,
                        title=item.get("title", "Bài tập AI gợi ý"),
                        template_type=item.get("template_type", template_type),
                        difficulty_level=int(item.get("difficulty_level", 1)),
                        payload_json=item.get("payload_json", {}),
                        status="draft",
                        created_by_ai=True,
                        created_by=job.user_id,
                    )
                    db.add(act)
                    await db.flush()
                    created_ids.append(str(act.id))

                job.result_json = {
                    "created_activity_ids": created_ids,
                    "cache_hit": cache_hit,
                    "provider": provider_used,
                }
                job.status = "completed"

            await db.commit()
        except Exception as exc:
            job.status = "failed"
            job.error_message = str(exc)
            await db.commit()


async def run_ai_job_task(_ctx: dict, job_id_str: str) -> None:
    await execute_ai_job(job_id_str)


def _get_redis_settings() -> RedisSettings:
    settings = get_settings()
    return RedisSettings.from_dsn(settings.redis_url)


class WorkerSettings:
    functions = [run_ai_job_task]
    redis_settings = _get_redis_settings()
