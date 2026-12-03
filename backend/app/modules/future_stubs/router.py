from fastapi import APIRouter, HTTPException, status

from app.core.config import get_settings

router = APIRouter(prefix="/api/v1", tags=["Đợt 4 Backlog: Xe bus, Học phí/VietQR & Zalo OA (Feature-Flagged)"])


@router.get("/future/status")
async def get_future_flags_status():
    settings = get_settings()
    return {
        "modules": {
            "mod_8_bus": {
                "enabled": settings.enable_bus_module,
                "name": "Quản lý Xe bus & Điểm danh GPS/QR lên xuống xe",
                "phase": "Đợt 4 (Backlog)",
                "tables_ready": ["bus_routes", "bus_assignments", "bus_boarding_logs"],
            },
            "mod_17_finance": {
                "enabled": settings.enable_finance_module,
                "name": "Thu học phí, Công nợ & Đối soát VietQR/PayOS",
                "phase": "Đợt 4 (Backlog)",
                "tables_ready": [
                    "fee_schedules_future",
                    "student_invoices_future",
                    "payment_transactions_future",
                ],
            },
            "zalo_oa": {
                "enabled": settings.enable_zalo_oa,
                "name": "Zalo OA ZNS Adapter",
                "phase": "Đợt 4 (Backlog)",
                "adapter_ready": "ZaloOAAdapter",
            },
        },
        "enable_bus_module": settings.enable_bus_module,
        "enable_finance_module": settings.enable_finance_module,
        "enable_zalo_oa": settings.enable_zalo_oa,
    }


@router.get("/bus/routes")
async def bus_routes_stub():
    settings = get_settings()
    if not settings.enable_bus_module:
        raise HTTPException(
            status_code=status.HTTP_501_NOT_IMPLEMENTED,
            detail="Module 8 (Xe bus đưa đón) thuộc Backlog Đợt 4 và đang tắt (ENABLE_BUS_MODULE=false).",
        )
    return {"items": [], "status": "enabled_stub"}


@router.get("/finance/invoices")
async def finance_invoices_stub():
    settings = get_settings()
    if not settings.enable_finance_module:
        raise HTTPException(
            status_code=status.HTTP_501_NOT_IMPLEMENTED,
            detail="Module 17 (Thu học phí & VietQR) thuộc Backlog Đợt 4 và đang tắt (ENABLE_FINANCE_MODULE=false).",
        )
    return {"items": [], "status": "enabled_stub"}


@router.post("/zalo/test")
async def zalo_test_stub():
    settings = get_settings()
    if not settings.enable_zalo_oa:
        raise HTTPException(
            status_code=status.HTTP_501_NOT_IMPLEMENTED,
            detail="Tích hợp Zalo OA đang tắt (ENABLE_ZALO_OA=false — Backlog Đợt 4).",
        )
    return {"ok": True, "status": "enabled_stub"}
