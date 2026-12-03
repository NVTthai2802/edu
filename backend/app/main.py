from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import get_settings
from app.core.rate_limit import close_redis
from app.db.session import close_engine
from app.modules.ai.router import router as ai_router
from app.modules.ai.vision.onnx_recognizer import preload_models
from app.modules.attendance_behavior.router import router as att_behavior_router
from app.modules.campus_services.router import router as campus_router
from app.modules.communication.notifications_router import router as notifications_router
from app.modules.communication.router import router as communication_router
from app.modules.communication.ws import ws_router
from app.modules.curriculum.router import router as curriculum_router
from app.modules.future_stubs.router import router as future_stubs_router
from app.modules.iam.router import router as iam_router
from app.modules.learning.router import router as learning_router
from app.modules.orders_inventory.router import router as orders_inventory_router
from app.modules.organization.router import router as organization_router
from app.modules.school_ops.admissions_router import router as admissions_router
from app.modules.school_ops.hr_router import router as hr_router
from app.modules.school_ops.router import router as school_ops_router
from app.modules.school_ops.timetable_router import router as timetable_router


@asynccontextmanager
async def lifespan(_: FastAPI):
    preload_models()
    yield
    await close_redis()
    await close_engine()


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title=settings.app_name,
        version="1.0.0",
        description="Hệ Thống Quản Trị Trường Tiểu Học (ERP + LMS) Tích Hợp AI Lai",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.get("/api/v1/health", tags=["System"])
    async def health():
        return {"status": "ok", "service": "edu-primary-backend", "env": settings.app_env}

    app.include_router(iam_router)
    app.include_router(organization_router)
    app.include_router(curriculum_router)
    app.include_router(learning_router)
    app.include_router(att_behavior_router)
    app.include_router(timetable_router)
    app.include_router(notifications_router)
    app.include_router(campus_router)
    app.include_router(communication_router)
    app.include_router(school_ops_router)
    app.include_router(admissions_router)
    app.include_router(hr_router)
    app.include_router(orders_inventory_router)
    app.include_router(future_stubs_router)
    app.include_router(ws_router)
    app.include_router(ai_router)
    return app


app = create_app()
