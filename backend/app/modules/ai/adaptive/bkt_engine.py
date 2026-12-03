from datetime import date, datetime, timedelta, timezone
from typing import Any
import uuid


# Standard primary-education BKT parameters
P_L0 = 0.35
P_TRANSIT = 0.18
P_SLIP = 0.10
P_GUESS = 0.20


def update_bkt_mastery(
    prior: float,
    *,
    is_correct: bool,
    hints_used: int = 0,
) -> float:
    """Bayesian Knowledge Tracing posterior mastery update + learning transition."""
    p_l = max(0.02, min(0.99, prior))
    effective_correct = is_correct and hints_used == 0

    if effective_correct:
        num = p_l * (1.0 - P_SLIP)
        den = num + (1.0 - p_l) * P_GUESS
    elif is_correct:
        # Correct with hints gives softer evidence
        num = p_l * 0.72
        den = num + (1.0 - p_l) * 0.35
    else:
        num = p_l * P_SLIP
        den = num + (1.0 - p_l) * (1.0 - P_GUESS)

    p_posterior = num / den if den > 0 else p_l
    p_next = p_posterior + (1.0 - p_posterior) * P_TRANSIT
    return round(max(0.05, min(0.99, p_next)), 4)


def compute_tt27_level(p_mastery: float) -> str:
    if p_mastery >= 0.80:
        return "T"
    if p_mastery >= 0.50:
        return "H"
    return "C"


def compute_next_review(p_mastery: float, consecutive_correct: int) -> datetime:
    if p_mastery < 0.50:
        days = 1
    elif consecutive_correct >= 3 and p_mastery >= 0.85:
        days = 7
    elif p_mastery >= 0.75:
        days = 4
    else:
        days = 2
    return datetime.now(timezone.utc) + timedelta(days=days)


def cluster_students_by_ability(
    student_scores: list[dict[str, Any]],
) -> dict[uuid.UUID, str]:
    """Deterministic 1D K-Means / threshold clustering into 4 pedagogical clusters (<2ms)."""
    if not student_scores:
        return {}

    clusters: dict[uuid.UUID, str] = {}
    for row in student_scores:
        sid = row["student_id"]
        avg_m = float(row.get("avg_mastery", 0.35))
        if avg_m >= 0.82:
            clusters[sid] = "Vượt chuẩn"
        elif avg_m >= 0.65:
            clusters[sid] = "Vững cơ bản"
        elif avg_m >= 0.48:
            clusters[sid] = "Cần củng cố kỹ năng"
        else:
            clusters[sid] = "Cần hỗ trợ sát"
    return clusters


def generate_tt27_comment(
    *,
    student_name: str,
    subject_name: str,
    level: str,
    top_errors: list[str] | None = None,
) -> str:
    first_name = student_name.strip().split()[-1] if student_name.strip() else "Con"
    errors = top_errors or []

    if level == "T":
        return (
            f"Em {first_name} nắm vững kiến thức môn {subject_name}, hoàn thành tốt các bài tập "
            f"vận dụng và có tinh thần chủ động tích cực trong giờ học."
        )
    if level == "H":
        if "forgot_carry" in errors or "forgot_borrow" in errors:
            return (
                f"Em {first_name} hoàn thành yêu cầu môn {subject_name}, hiểu bài nhưng đôi lúc còn "
                f"nhầm phép tính có nhớ; cần luyện thêm để tính toán cẩn thận hơn."
            )
        return (
            f"Em {first_name} hoàn thành nội dung cơ bản môn {subject_name}, chăm chú lắng nghe; "
            f"tiếp tục phát huy tốc độ làm bài và tự kiểm tra kết quả."
        )
    return (
        f"Em {first_name} cần được thầy/cô và gia đình kèm sát thêm các kỹ năng nền tảng môn "
        f"{subject_name} thông qua phiếu ôn tập cá nhân hóa hằng tuần."
    )


def generate_30s_parent_digest(
    *,
    student_name: str,
    cluster: str,
    mastered_titles: list[str],
    focus_titles: list[str],
    stars_count: int = 0,
) -> str:
    first_name = student_name.strip().split()[-1] if student_name.strip() else "Bé"
    strengths = ", ".join(mastered_titles[:2]) if mastered_titles else "chuyên cần tham gia lớp"
    focus = ", ".join(focus_titles[:2]) if focus_titles else "duy trì thói quen luyện đọc và tính nhẩm 10 phút/ngày"
    return (
        f"Bản tin 30s của bé {first_name} (Nhóm: {cluster}): "
        f"Tuần này bé làm tốt phần {strengths}"
        + (f" và đạt {stars_count} sao khen thưởng." if stars_count > 0 else ".")
        + f" Gợi ý tuần tới cùng con ôn: {focus}."
    )
