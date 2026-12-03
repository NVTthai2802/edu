from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(ROOT_DIR.parent / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_env: str = "development"
    app_name: str = "EduPrimary AI Platform"
    domain: str = "localhost"
    cors_origins: str = "http://localhost:3000,http://127.0.0.1:3000"

    # PostgreSQL 16 & Redis 7
    database_url: str = (
        "postgresql+asyncpg://school_ai:school_ai_dev_password@localhost:5432/school_ai"
    )
    redis_url: str = "redis://localhost:6379/0"
    arq_inline_mode: bool = True

    # Security & JWT
    jwt_secret: str = "change-this-to-a-long-random-32-byte-secret-in-production"
    jwt_algorithm: str = "HS256"
    jwt_access_minutes: int = 60
    jwt_refresh_days: int = 14
    kid_mode_jwt_minutes: int = 120
    audit_ip_salt: str = "primary-school-audit-salt"

    # ONNX / Edge AI (Tầng 1 - 0đ Vĩnh Viễn)
    models_store_dir: str = str(ROOT_DIR / "models_store")
    ort_intra_op_num_threads: int = 2
    ort_inter_op_num_threads: int = 1
    kidlearn_recognition_confidence: float = 0.25
    max_vision_image_bytes: int = 5 * 1024 * 1024
    snapshot_default_retention_days: int = 30

    # Pluggable Cloud AIProvider (Tầng 2)
    ai_provider: Literal["gemini", "openai_compatible", "fallback"] = "gemini"
    gemini_api_key: str = ""
    gemini_model: str = "gemini-2.0-flash"
    local_llm_base_url: str = "http://localhost:11434/v1"
    local_llm_api_key: str = "ollama"
    local_llm_model: str = "qwen2.5:7b-instruct"
    ai_quota_copilot_daily: int = 5
    ai_quota_vision_daily: int = 3
    ai_cache_ttl_seconds: int = 604800

    # Storage & R2
    local_storage_dir: str = str(ROOT_DIR / "storage")
    r2_endpoint: str = ""
    r2_bucket: str = ""
    r2_access_key_id: str = ""
    r2_secret_access_key: str = ""

    # Web Push
    vapid_public_key: str = ""
    vapid_private_key: str = ""
    vapid_subject: str = "mailto:admin@truongtieuhoc.edu.vn"

    # Đợt 4 Feature Flags
    enable_bus_module: bool = False
    enable_finance_module: bool = False
    enable_zalo_oa: bool = False

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def models_path(self) -> Path:
        return Path(self.models_store_dir)

    @property
    def storage_path(self) -> Path:
        path = Path(self.local_storage_dir)
        path.mkdir(parents=True, exist_ok=True)
        return path


@lru_cache
def get_settings() -> Settings:
    return Settings()
