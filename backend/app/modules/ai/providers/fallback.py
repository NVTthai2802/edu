import random
import re
from typing import Any

from app.modules.ai.providers.base import AIProvider, ProviderResult


class DeterministicFallbackProvider(AIProvider):
    """0đ deterministic Vietnamese pedagogical fallback when Cloud key is unset or quota exceeded."""

    provider_name = "fallback"
    model_name = "pedagogical-rule-engine-v1"

    async def generate_structured_json(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        schema_hint: str,
    ) -> ProviderResult:
        lower = f"{schema_hint} {user_prompt}".lower()
        if "cv2345" in lower or "giáo án" in lower or "lesson_plan" in lower:
            topic_match = re.search(r"bài[:\s]+([^\n.]+)", user_prompt, re.IGNORECASE)
            topic = topic_match.group(1).strip() if topic_match else "Bài học SGK Kết nối tri thức"
            return ProviderResult(
                provider=self.provider_name,
                model_name=self.model_name,
                data={
                    "title": f"Giáo án CV 2345: {topic}",
                    "yeu_cau_can_dat": (
                        f"1. Kiến thức, kỹ năng: Học sinh nhận biết và vận dụng được nội dung '{topic}'.\n"
                        "2. Năng lực: Tự chủ, giao tiếp hợp tác, giải quyết vấn đề Toán/Tiếng Việt.\n"
                        "3. Phẩm chất: Chăm chỉ, trung thực, trách nhiệm."
                    ),
                    "do_dung_day_hoc": "SGK Kết nối tri thức, bảng phụ, thẻ số/hình học, máy tính bảng/Camera AI (MediaPipe + ONNX).",
                    "hoat_dong": [
                        {
                            "ten": "1. Khởi động (5 phút)",
                            "muc_tieu": "Tạo hứng thú, kết nối kiến thức bài cũ.",
                            "cach_tien_hanh": "Trò chơi Camera AI giơ ngón tay nhanh (MediaPipe) ôn tập kiến thức nền.",
                        },
                        {
                            "ten": "2. Khám phá (12 phút)",
                            "muc_tieu": f"Hình thành kiến thức mới cho bài '{topic}'.",
                            "cach_tien_hanh": "GV hướng dẫn quan sát trực quan từ SGK, học sinh thảo luận nhóm đôi.",
                        },
                        {
                            "ten": "3. Luyện tập (12 phút)",
                            "muc_tieu": "Thực hành giải quyết bài tập trọng tâm.",
                            "cach_tien_hanh": "Học sinh thực hành trên bộ bài tập tương tác 6 mẫu JSON và đối chiếu kết quả.",
                        },
                        {
                            "ten": "4. Vận dụng (6 phút)",
                            "muc_tieu": "Liên hệ thực tiễn và dặn dò ở nhà.",
                            "cach_tien_hanh": "Giao nhiệm vụ luyện tập theo kế hoạch cá nhân hóa BKT trên Kid Mode.",
                        },
                    ],
                    "goi_y_camera_ai": "Dùng mẫu Camera đếm ngón tay hoặc Vẽ không khí AirDraw (quickdraw/best.onnx) ở phần Khởi động.",
                },
            )

        # Generate deterministic interactive activities JSON
        a = random.randint(12, 48)
        b = random.randint(14, 39)
        ans = a + b
        return ProviderResult(
            provider=self.provider_name,
            model_name=self.model_name,
            data={
                "activities": [
                    {
                        "title": f"Tính nhanh: {a} + {b}",
                        "template_type": "multiple_choice",
                        "difficulty_level": 1,
                        "payload_json": {
                            "question": f"Kết quả của phép tính {a} + {b} là bao nhiêu?",
                            "options": [
                                {"id": "a", "text": str(ans), "is_correct": True, "error_code": "correct"},
                                {"id": "b", "text": str(ans - 10), "is_correct": False, "error_code": "forgot_carry"},
                                {"id": "c", "text": str(ans + 1), "is_correct": False, "error_code": "calculation_error"},
                                {"id": "d", "text": str(ans + 10), "is_correct": False, "error_code": "place_value_shift"},
                            ],
                        },
                    },
                    {
                        "title": f"Đặt tính từng bước: {a} + {b}",
                        "template_type": "math_step_solver",
                        "difficulty_level": 2,
                        "payload_json": {
                            "expression": f"{a} + {b}",
                            "left": a,
                            "right": b,
                            "operator": "+",
                            "answer": ans,
                            "steps": [
                                {"prompt": f"Hàng đơn vị: {a % 10} + {b % 10} bằng mấy?", "expected": (a % 10) + (b % 10)},
                                {"prompt": f"Kết quả cuối cùng của {a} + {b} là:", "expected": ans, "error_code": "forgot_carry"},
                            ],
                        },
                    },
                ]
            },
        )

    async def extract_vision_json(
        self,
        *,
        instruction: str,
        image_base64: str,
    ) -> ProviderResult:
        # Safe deterministic structure when no cloud Vision key is provided
        return ProviderResult(
            provider=self.provider_name,
            model_name=self.model_name,
            data={
                "problem_type": "arithmetic",
                "expression": "47 + 28",
                "left": 47,
                "right": 28,
                "operator": "+",
                "student_answer": 65,
                "student_remainder": None,
                "extracted_text": "47 + 28 = 65 (mẫu dự phòng khi chưa cấu hình GEMINI_API_KEY)",
                "notes": "Chưa cấu hình GEMINI_API_KEY, đang chạy chế độ mô phỏng xác minh toán học Python.",
            },
        )
