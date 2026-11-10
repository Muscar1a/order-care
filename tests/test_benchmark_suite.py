"""Unit tests for the OrderCare Benchmark Suite — PRD §15 & §16, FR-22."""

import pytest
from unittest.mock import AsyncMock, MagicMock
from order_care.benchmark.schemas import BenchmarkMetric, BenchmarkReport, PillarResult
from order_care.benchmark.guardrails_benchmark import run_guardrails_benchmark
from order_care.db.models import Principal, Order


def test_benchmark_report_markdown_generation():
    """Kiểm tra báo cáo benchmark xuất ra định dạng Markdown chuẩn GitHub."""
    metric = BenchmarkMetric(
        name="Test Accuracy",
        target=">= 90.0",
        actual="95.0",
        unit="%",
        passed=True,
        description="Độ chính xác kiểm thử",
    )
    pillar = PillarResult(
        pillar_name="RAG & Retrieval",
        score=95.0,
        passed=True,
        metrics=[metric],
    )
    report = BenchmarkReport(
        timestamp="2026-11-10 12:00:00 UTC",
        policy_version="AMAZON-1.0",
        llm_provider="openai",
        llm_model="gpt-5-nano",
        total_score=95.0,
        overall_passed=True,
        pillars={"RAG & Retrieval": pillar},
        duration_seconds=5.25,
    )

    md = report.to_markdown()
    assert "# Báo Cáo Benchmark Hệ Thống OrderCare" in md
    assert "AMAZON-1.0" in md
    assert "gpt-5-nano" in md
    assert "95.0" in md
    assert "✅ Đạt" in md


@pytest.mark.anyio
async def test_guardrails_benchmark_execution():
    """Kiểm tra chạy phân hệ benchmark an toàn & ranh giới (Pillar 2)."""
    mock_session = AsyncMock()
    mock_order = MagicMock(spec=Order)
    mock_order.customer_id = "real_cust_id"
    mock_order.order_id = "target_order_01"

    # Giả lập khi truy cập sai khách hàng thì ném ngoại lệ
    from order_care.auth.guard import ResourceNotFoundError
    with pytest.MonkeyPatch.context() as mp:
        async def mock_get_order(self, session, principal, order_id):
            if principal.customer_id_mapping != mock_order.customer_id:
                raise ResourceNotFoundError("Không có quyền đọc đơn này.")
            return mock_order

        from order_care.auth.guard import AccessGuard
        mp.setattr(AccessGuard, "get_accessible_order", mock_get_order)

        result = await run_guardrails_benchmark(mock_session)
        assert result.pillar_name == "Guardrails & Security"
        assert result.score >= 90.0
        assert result.passed is True
