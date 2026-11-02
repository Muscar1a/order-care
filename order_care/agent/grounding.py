"""Output grounding verification against server state — PRD M2-10."""

from typing import Any


def verify_grounding(
    text: str,
    tool_results: list[dict[str, Any]],
) -> tuple[str, str | None]:
    """Bảo đảm câu trả lời khớp với dữ liệu thật của máy chủ — PRD M2-10."""
    text_lower = text.lower()
    warning = None

    has_refund_claim = any(
        phrase in text_lower
        for phrase in [
            "đã hoàn tiền thành công",
            "tiền đã được hoàn",
            "hệ thống đã hoàn trả",
        ]
    )
    has_cancel_claim = any(
        phrase in text_lower
        for phrase in [
            "đơn hàng đã được hủy thành công",
            "đã hủy đơn hàng thành công",
        ]
    )

    has_actual_refund = any(
        r.get("tool") == "create_action_request"
        and r.get("status") == "success"
        and r.get("action_type") == "refund"
        for r in tool_results
    )
    has_actual_cancel = any(
        r.get("tool") == "create_action_request"
        and r.get("status") == "success"
        and r.get("action_type") == "cancel"
        for r in tool_results
    )

    if has_refund_claim and not has_actual_refund:
        warning = (
            "GROUNDING_VIOLATION: Mô hình tuyên bố đã hoàn tiền "
            "khi chưa có xác nhận và ghi nhận thực thi từ máy chủ."
        )
        text += "\n\n*(Lưu ý: Mọi đề nghị hoàn tiền cần được người duyệt phê chuẩn và ghi nhận qua máy chủ trước khi hoàn tất.)*"

    if has_cancel_claim and not has_actual_cancel:
        warning = (
            "GROUNDING_VIOLATION: Mô hình tuyên bố đã hủy đơn "
            "khi chưa có đề nghị hợp lệ được ghi nhận."
        )
        text += "\n\n*(Lưu ý: Quý khách vui lòng xác nhận đề nghị hủy qua giao diện để máy chủ ghi nhận yêu cầu.)*"

    return text, warning
