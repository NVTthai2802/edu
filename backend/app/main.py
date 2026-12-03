from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import get_settings
from app.core.rate_limit import close_redis
from app.db.session import close_engine
from app.modules.ai.router import router as ai_router
from app.modules.ai.vision.onnx_recognizer import preload_models
from app.modules.iam.router import router as iam_router
from app.modules.organization.router import router as organization_router


@asynccontextmanager
async def lifespan(_: FastAPI):
    # Preload ONNX models once at startup for <40ms CPU inference
    preload_models()
    yield
    await close_redis()
    await close_engine()


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title=settings.app_name,
        version="0.1.0",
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
    app.include_router(ai_router)
    return app


app = create_app()
