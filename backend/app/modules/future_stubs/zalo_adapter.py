from abc import ABC, abstractmethod
from dataclasses import dataclass

from app.core.config import get_settings


@dataclass
class ZaloSendResult:
    delivered: bool
    provider: str
    detail: str


class ZaloOAAdapter(ABC):
    """Interface stub for Backlog Đợt 4: Zalo Official Account ZNS integration."""

    @abstractmethod
    async def send_zns_template(
        self, phone: str, template_id: str, params: dict[str, str]
    ) -> ZaloSendResult:
        raise NotImplementedError


class DisabledZaloOAAdapter(ZaloOAAdapter):
    async def send_zns_template(
        self, phone: str, template_id: str, params: dict[str, str]
    ) -> ZaloSendResult:
        return ZaloSendResult(
            delivered=False,
            provider="disabled",
            detail="Zalo OA đang tắt (ENABLE_ZALO_OA=false — Backlog Đợt 4).",
        )


def get_zalo_oa_adapter() -> ZaloOAAdapter:
    settings = get_settings()
    if not settings.enable_zalo_oa:
        return DisabledZaloOAAdapter()
    return DisabledZaloOAAdapter()
