"""Deterministic Python Math Verifier for handwritten notebook grading (zero LLM math hallucination)."""
from typing import Any


def verify_arithmetic_solution(extracted: dict[str, Any]) -> dict[str, Any]:
    left = extracted.get("left")
    right = extracted.get("right")
    op = str(extracted.get("operator") or "").strip()
    student_ans = extracted.get("student_answer")
    student_rem = extracted.get("student_remainder")

    if left is None or right is None or op not in {"+", "-", "*", "x", "×", "/", ":"}:
        return {
            "verified": False,
            "is_correct": False,
            "error_code": "unparsed_expression",
            "expected_answer": None,
            "expected_remainder": None,
            "feedback": "Chưa nhận dạng đủ phép tính trên trang vở. Con chụp rõ nét và đủ sáng hơn nhé!",
        }

    try:
        a = int(left)
        b = int(right)
        ans = int(student_ans) if student_ans is not None else None
        rem = int(student_rem) if student_rem is not None else 0
    except (TypeError, ValueError):
        return {
            "verified": False,
            "is_correct": False,
            "error_code": "invalid_numbers",
            "expected_answer": None,
            "expected_remainder": None,
            "feedback": "Chưa đọc được rõ chữ số bài làm.",
        }

    expected_rem: int | None = None
    if op == "+":
        expected = a + b
    elif op == "-":
        expected = a - b
    elif op in {"*", "x", "×"}:
        expected = a * b
    else:
        if b == 0:
            return {
                "verified": True,
                "is_correct": False,
                "error_code": "divide_by_zero",
                "expected_answer": None,
                "expected_remainder": None,
                "feedback": "Không thể chia cho số 0 nhé con!",
            }
        expected = a // b
        expected_rem = a % b

    if ans is None:
        return {
            "verified": True,
            "is_correct": False,
            "error_code": "missing_answer",
            "expected_answer": expected,
            "expected_remainder": expected_rem,
            "feedback": f"Con chưa viết đáp án cuối cùng cho phép tính {a} {op} {b}.",
        }

    # Check exact correctness
    if expected_rem is not None:
        is_correct = (ans == expected) and (rem == expected_rem)
    else:
        is_correct = ans == expected

    if is_correct:
        return {
            "verified": True,
            "is_correct": True,
            "error_code": "correct",
            "expected_answer": expected,
            "expected_remainder": expected_rem,
            "feedback": f"Tuyệt vời! Phép tính {a} {op} {b} = {expected}"
            + (f" (dư {expected_rem})" if expected_rem else "")
            + " hoàn toàn chính xác!",
        }

    # Diagnose pedagogical error taxonomy deterministically
    error_code = "calculation_error"
    feedback = f"Đáp án đúng của {a} {op} {b} là {expected}."

    if op == "+" and ((a % 10) + (b % 10) >= 10) and (ans == expected - 10):
        error_code = "forgot_carry"
        feedback = (
            f"Con tính gần đúng rồi! Ở hàng đơn vị {a % 10} + {b % 10} = {(a % 10) + (b % 10)}, "
            f"con nhớ cộng thêm 1 vào hàng chục nhé. Đáp án đúng là {expected}."
        )
    elif op == "-" and ((a % 10) < (b % 10)) and (ans == expected + 10):
        error_code = "forgot_borrow"
        feedback = (
            f"Chú ý phép trừ có nhớ: hàng đơn vị {a % 10} nhỏ hơn {b % 10} nên cần mượn 1 chục, "
            f"khi trừ hàng chục phải bớt đi 1 nhé. Đáp án đúng là {expected}."
        )
    elif op in {"/", ":"} and student_rem is not None and rem >= b:
        error_code = "remainder_ge_divisor"
        feedback = (
            f"Số dư ({rem}) phải luôn nhỏ hơn số chia ({b}) con nhé! "
            f"Thương đúng là {expected}, dư {expected_rem}."
        )
    elif op in {"*", "x", "×"} and abs(ans - expected) in {9, 10, 90, 100}:
        error_code = "place_value_shift"
        feedback = f"Con kiểm tra lại vị trí đặt tích riêng khi nhân nhé. Đáp án đúng là {expected}."

    return {
        "verified": True,
        "is_correct": False,
        "error_code": error_code,
        "expected_answer": expected,
        "expected_remainder": expected_rem,
        "feedback": feedback,
    }
