import base64
from datetime import date, timedelta
import os
import tempfile
import time
import uuid

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.rbac import (
    CurrentUserContext,
    assert_class_access,
    assert_student_access,
    get_current_user,
    require_permissions,
)
from app.db.base import utcnow
from app.db.session import get_db
from app.modules.ai.adaptive.bkt_engine import (
    cluster_students_by_ability,
    generate_30s_parent_digest,
)
from app.modules.ai.documents.extractor import compute_sha256, process_document
from app.modules.ai.documents.summarizer import summarize_text
from app.modules.ai.models import AIContentCache, AIJob, AIUsageLog
from app.modules.ai.providers.quota_guard import run_with_quota_and_cache
from app.modules.ai.schemas import (
    DocumentSummaryRequest,
    EvaluateReadingRequest,
    GenerateActivitiesJobRequest,
    GenerateClassPlansRequest,
    GenerateLessonPlanJobRequest,
    GradeNotebookRequest,
    VisionRecognizeRequest,
)
from app.modules.ai.speech.reading_evaluator import evaluate_reading
from app.modules.ai.vision.math_verifier import verify_arithmetic_solution
from app.modules.ai.vision.onnx_recognizer import decode_image, get_models_status, recognize_from_image
from app.modules.attendance_behavior.models import BehaviorRecord
from app.modules.curriculum.models import Activity, KnowledgeComponent
from app.modules.iam.models import ParentalConsent, Student
from app.modules.learning.models import Attempt, StudentMastery, StudyPlan, StudyPlanItem
from app.modules.organization.models import ClassEnrollment
from app.workers.arq_worker import execute_ai_job

router = APIRouter(prefix="/api/v1/ai", tags=["AI Lai Engine"])


@router.get("/models/status")
async def models_status():
    return {"models": get_models_status()}


@router.post("/vision/recognize")
async def recognize_vision(
    payload: VisionRecognizeRequest,
    _: CurrentUserContext = Depends(get_current_user),
):
    return recognize_from_image(payload.model_key, payload.image)


@router.post("/vision/grade-notebook")
async def grade_notebook_snapshot(
    payload: GradeNotebookRequest,
    current_user: CurrentUserContext = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Tier 2 Vision extraction (zero-PII) + Python DeterministicMathVerifier + Nghị định 13 Consent TTL."""
    settings = get_settings()
    student_id = payload.student_id or current_user.kid_mode_student_id or current_user.student_id
    if student_id:
        await assert_student_access(db, current_user, student_id)

    # Validate image payload
    decode_image(payload.image)

    # Zero-PII instruction: NEVER pass student name/code to Cloud Vision provider
    instruction = (
        "Extract handwritten primary-school arithmetic from this notebook photo as strict JSON: "
        "{problem_type, expression, left (int), right (int), operator ('+'|'-'|'*'|'/'), "
        "student_answer (int or null), student_remainder (int or null), extracted_text, notes}. "
        + (f"Expected exercise context: {payload.expected_expression}." if payload.expected_expression else "")
    )
    img_hash = compute_sha256(payload.image.encode("utf-8"))[:24]
    extracted, cache_hit, provider_used = await run_with_quota_and_cache(
        db,
        user_id=current_user.user_id,
        feature_type="notebook_vision",
        cache_key=f"nbv:{img_hash}:{payload.expected_expression or 'any'}",
        user_prompt=instruction,
        vision_image_b64=payload.image,
    )

    verification = verify_arithmetic_solution(extracted)

    # Nghị định 13/2023/NĐ-CP: Only save snapshot if Parental Consent is explicitly granted!
    stored_key: str | None = None
    expires_at = None
    if student_id:
        consent = (
            await db.execute(
                select(ParentalConsent).where(
                    ParentalConsent.student_id == student_id,
                    ParentalConsent.allow_camera_snapshot_storage.is_(True),
                    ParentalConsent.revoked_at.is_(None),
                )
            )
        ).scalar_one_or_none()
        if consent is not None:
            raw_b64 = payload.image.split(",", 1)[1] if "," in payload.image else payload.image
            snap_bytes = base64.b64decode(raw_b64)
            rel_key = f"snapshots/{student_id}_{uuid.uuid4().hex[:10]}.webp"
            target_path = settings.storage_path / rel_key
            target_path.parent.mkdir(parents=True, exist_ok=True)
            target_path.write_bytes(snap_bytes)
            stored_key = rel_key
            expires_at = utcnow() + timedelta(days=consent.retention_days)

    if student_id and payload.activity_id:
        act = await db.get(Activity, payload.activity_id)
        if act:
            db.add(
                Attempt(
                    student_id=student_id,
                    activity_id=payload.activity_id,
                    score=100.0 if verification["is_correct"] else 20.0,
                    max_score=100.0,
                    error_code=verification["error_code"],
                    input_mode="camera_snapshot",
                    detail_json={"extracted": extracted, "verification": verification},
                    snapshot_storage_key=stored_key,
                    snapshot_expires_at=expires_at,
                )
            )

    await db.commit()
    return {
        "extracted": extracted,
        "verification": verification,
        "provider": provider_used,
        "cache_hit": cache_hit,
        "snapshot_stored": stored_key is not None,
        "snapshot_expires_at": expires_at,
    }


@router.post("/speech/evaluate-reading")
async def evaluate_reading_endpoint(
    payload: EvaluateReadingRequest,
    _: CurrentUserContext = Depends(get_current_user),
):
    return evaluate_reading(payload.reference_text, payload.spoken_text)


@router.post("/documents/extract")
async def extract_document_endpoint(
    file: UploadFile = File(...),
    current_user: CurrentUserContext = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    if not file.filename:
        raise HTTPException(status_code=400, detail="Thiếu tên tệp tải lên.")

    raw_bytes = await file.read()
    file_sha256 = compute_sha256(raw_bytes)
    suffix = os.path.splitext(file.filename)[1].lower()

    fd, temp_path = tempfile.mkstemp(suffix=suffix)
    try:
        with os.fdopen(fd, "wb") as fh:
            fh.write(raw_bytes)
        result = process_document(temp_path, file.filename)
        result["file_sha256"] = file_sha256
        result["filename"] = file.filename

        # If image upload, run Vision OCR via Pluggable AIProvider + Content Hash Cache
        if result["needs_vision_ocr"] and result["file_type"] == "image":
            b64 = base64.b64encode(raw_bytes).decode("ascii")
            ocr_data, cache_hit, provider = await run_with_quota_and_cache(
                db,
                user_id=current_user.user_id,
                feature_type="doc_ocr",
                cache_key=f"dococr:{file_sha256}",
                file_sha256=file_sha256,
                user_prompt=(
                    "Extract all Vietnamese primary-school textbook content, exercises, and math formulas "
                    "from this page image into JSON: {extracted_text, topic, key_objectives}."
                ),
                vision_image_b64=b64,
            )
            await db.commit()
            result["text"] = str(ocr_data.get("extracted_text") or "")
            result["ocr_provider"] = provider
            result["cache_hit"] = cache_hit

        return result
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    finally:
        if os.path.exists(temp_path):
            os.remove(temp_path)


@router.post("/documents/summarize")
async def summarize_document_endpoint(
    payload: DocumentSummaryRequest,
    _: CurrentUserContext = Depends(get_current_user),
):
    return summarize_text(payload.text, ratio=payload.ratio, max_sentences=payload.max_sentences)


# ---------------------------------------------------------------------------
# Async AI Copilot Jobs (CV 2345 Lesson Plan & Interactive Activity Gen)
# ---------------------------------------------------------------------------
@router.post("/jobs/generate-lesson-plan")
async def enqueue_lesson_plan_job(
    payload: GenerateLessonPlanJobRequest,
    actor: CurrentUserContext = Depends(require_permissions("ai:use_copilot")),
    db: AsyncSession = Depends(get_db),
):
    job = AIJob(
        user_id=actor.user_id,
        job_type="generate_lesson_plan",
        status="queued",
        payload_json={
            "lesson_id": str(payload.lesson_id) if payload.lesson_id else None,
            "title": payload.title,
            "source_text": payload.source_text,
            "file_sha256": payload.file_sha256,
            "staff_id": str(actor.staff_id) if actor.staff_id else None,
        },
    )
    db.add(job)
    await db.commit()
    await db.refresh(job)

    settings = get_settings()
    if settings.arq_inline_mode:
        await execute_ai_job(str(job.id))
        await db.refresh(job)
    else:
        from arq import create_pool
        from arq.connections import RedisSettings

        pool = await create_pool(RedisSettings.from_dsn(settings.redis_url))
        await pool.enqueue_job("run_ai_job_task", str(job.id))
        await pool.close()

    return {"job_id": str(job.id), "status": job.status, "result": job.result_json}


@router.post("/jobs/generate-activities")
async def enqueue_activities_job(
    payload: GenerateActivitiesJobRequest,
    actor: CurrentUserContext = Depends(require_permissions("ai:use_copilot")),
    db: AsyncSession = Depends(get_db),
):
    job = AIJob(
        user_id=actor.user_id,
        job_type="generate_activities",
        status="queued",
        payload_json={
            "kc_id": str(payload.kc_id),
            "lesson_id": str(payload.lesson_id) if payload.lesson_id else None,
            "template_type": payload.template_type,
            "source_text": payload.source_text,
            "file_sha256": payload.file_sha256,
        },
    )
    db.add(job)
    await db.commit()
    await db.refresh(job)

    settings = get_settings()
    if settings.arq_inline_mode:
        await execute_ai_job(str(job.id))
        await db.refresh(job)
    else:
        from arq import create_pool
        from arq.connections import RedisSettings

        pool = await create_pool(RedisSettings.from_dsn(settings.redis_url))
        await pool.enqueue_job("run_ai_job_task", str(job.id))
        await pool.close()

    return {"job_id": str(job.id), "status": job.status, "result": job.result_json}


@router.get("/jobs/{job_id}")
async def get_ai_job(
    job_id: uuid.UUID,
    _: CurrentUserContext = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    job = await db.get(AIJob, job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Không tìm thấy tác vụ AI.")
    return {
        "job_id": str(job.id),
        "job_type": job.job_type,
        "status": job.status,
        "result": job.result_json,
        "error_message": job.error_message,
    }


# ---------------------------------------------------------------------------
# Tier 1 0đ BKT Clustering & Zero-Hallucination Study Plan Builder (<20ms)
# ---------------------------------------------------------------------------
@router.post("/adaptive/generate-class-plans")
async def generate_class_bkt_plans(
    payload: GenerateClassPlansRequest,
    actor: CurrentUserContext = Depends(require_permissions("study_plans:approve")),
    db: AsyncSession = Depends(get_db),
):
    t0 = time.perf_counter()
    await assert_class_access(db, actor, payload.class_id)
    week_start = payload.week_start_date or (date.today() - timedelta(days=date.today().weekday()))

    students = (
        await db.execute(
            select(Student)
            .join(ClassEnrollment, ClassEnrollment.student_id == Student.id)
            .where(
                ClassEnrollment.class_id == payload.class_id,
                ClassEnrollment.status == "active",
                Student.deleted_at.is_(None),
            )
            .order_by(Student.full_name)
        )
    ).scalars().all()

    if not students:
        return {"generated": 0, "latency_ms": 0, "clusters": {}}

    sids = [s.id for s in students]
    mastery_rows = (
        await db.execute(select(StudentMastery).where(StudentMastery.student_id.in_(sids)))
    ).scalars().all()
    mastery_by_student: dict[uuid.UUID, list[StudentMastery]] = {}
    for m in mastery_rows:
        mastery_by_student.setdefault(m.student_id, []).append(m)

    published_acts = (
        await db.execute(
            select(Activity).where(Activity.status == "published", Activity.deleted_at.is_(None))
        )
    ).scalars().all()
    acts_by_kc: dict[uuid.UUID, list[Activity]] = {}
    for act in published_acts:
        acts_by_kc.setdefault(act.kc_id, []).append(act)

    kcs = {kc.id: kc for kc in (await db.execute(select(KnowledgeComponent))).scalars().all()}

    star_rows = (
        await db.execute(
            select(BehaviorRecord.student_id, func.coalesce(func.sum(BehaviorRecord.points), 0))
            .where(BehaviorRecord.student_id.in_(sids))
            .group_by(BehaviorRecord.student_id)
        )
    ).all()
    stars_by_student = {sid: int(pts) for sid, pts in star_rows}

    score_inputs = []
    for st in students:
        ms = mastery_by_student.get(st.id, [])
        avg_m = sum(m.p_mastery for m in ms) / len(ms) if ms else 0.55
        score_inputs.append({"student_id": st.id, "avg_mastery": avg_m})

    clusters = cluster_students_by_ability(score_inputs)
    cluster_counts: dict[str, int] = {}
    created_plans: list[dict] = []

    for st in students:
        cluster_label = clusters.get(st.id, "Vững cơ bản")
        cluster_counts[cluster_label] = cluster_counts.get(cluster_label, 0) + 1

        ms = sorted(mastery_by_student.get(st.id, []), key=lambda x: x.p_mastery)
        mastered_titles = [kcs[m.kc_id].title for m in ms if m.p_mastery >= 0.75 and m.kc_id in kcs]
        focus_kcs = [m.kc_id for m in ms if m.p_mastery < 0.75 and m.kc_id in kcs]
        if not focus_kcs and kcs:
            focus_kcs = list(kcs.keys())[:2]

        chosen_acts: list[tuple[Activity, uuid.UUID, str]] = []
        for kid in focus_kcs[:3]:
            candidates = acts_by_kc.get(kid, [])
            if candidates:
                reason = (
                    f"Củng cố kỹ năng '{kcs[kid].title}'"
                    if kid in kcs
                    else "Ôn tập trọng tâm tuần"
                )
                chosen_acts.append((candidates[0], kid, reason))

        if not chosen_acts and published_acts:
            for act in published_acts[:2]:
                chosen_acts.append((act, act.kc_id, "Luyện tập duy trì kỹ năng"))

        digest = generate_30s_parent_digest(
            student_name=st.full_name,
            cluster=cluster_label,
            mastered_titles=mastered_titles,
            focus_titles=[kcs[k].title for k in focus_kcs if k in kcs],
            stars_count=stars_by_student.get(st.id, 0),
        )

        plan = StudyPlan(
            student_id=st.id,
            class_id=payload.class_id,
            week_start_date=week_start,
            ability_cluster=cluster_label,
            status="draft",
            parent_digest_text=digest,
        )
        db.add(plan)
        await db.flush()

        for idx, (act, kid, reason) in enumerate(chosen_acts):
            db.add(
                StudyPlanItem(
                    study_plan_id=plan.id,
                    activity_id=act.id,
                    kc_id=kid,
                    reason=reason,
                    target_date=week_start + timedelta(days=idx + 1),
                )
            )
        created_plans.append(
            {
                "plan_id": str(plan.id),
                "student_id": str(st.id),
                "student_name": st.full_name,
                "ability_cluster": cluster_label,
                "items_count": len(chosen_acts),
            }
        )

    await db.commit()
    elapsed_ms = round((time.perf_counter() - t0) * 1000, 2)
    return {
        "generated": len(created_plans),
        "latency_ms": elapsed_ms,
        "clusters": cluster_counts,
        "plans": created_plans,
    }


@router.get("/admin/quota-usage")
async def get_ai_quota_usage(
    _: CurrentUserContext = Depends(require_permissions("ai:admin")),
    db: AsyncSession = Depends(get_db),
):
    settings = get_settings()
    rows = (
        await db.execute(
            select(
                AIUsageLog.feature_type,
                AIUsageLog.provider,
                AIUsageLog.cache_hit,
                func.count(AIUsageLog.id),
                func.coalesce(func.sum(AIUsageLog.input_tokens), 0),
                func.coalesce(func.sum(AIUsageLog.output_tokens), 0),
            ).group_by(AIUsageLog.feature_type, AIUsageLog.provider, AIUsageLog.cache_hit)
        )
    ).all()
    cache_entries = (await db.execute(select(func.count(AIContentCache.id)))).scalar_one()
    return {
        "active_provider": settings.ai_provider,
        "model": settings.gemini_model if settings.ai_provider == "gemini" else settings.local_llm_model,
        "daily_limits": {
            "copilot": settings.ai_quota_copilot_daily,
            "notebook_vision": settings.ai_quota_vision_daily,
        },
        "cache_entries_count": int(cache_entries),
        "breakdown": [
            {
                "feature_type": ft,
                "provider": prov,
                "cache_hit": ch,
                "calls": int(cnt),
                "input_tokens": int(itok),
                "output_tokens": int(otok),
            }
            for ft, prov, ch, cnt, itok, otok in rows
        ],
    }
