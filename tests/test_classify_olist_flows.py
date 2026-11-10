"""Kiểm thử phân loại luồng dữ liệu Olist cho M0-07."""

import json
from pathlib import Path

from scripts.classify_olist_flows import (
    DOC_MD,
    REPORT_JSON,
    STATUS_MAPPING,
)

ROOT = Path(__file__).resolve().parents[1]


def test_status_mapping_covers_all_olist_statuses():
    """Tất cả 8 trạng thái Olist phải có ánh xạ rõ ràng."""
    expected_statuses = {
        "created",
        "approved",
        "invoiced",
        "processing",
        "shipped",
        "delivered",
        "canceled",
        "unavailable",
    }
    assert set(STATUS_MAPPING.keys()) == expected_statuses
    for st, meta in STATUS_MAPPING.items():
        assert "normalized" in meta
        assert "lifecycle_stage" in meta
        assert "default_eligibility" in meta
        assert "rationale" in meta
    assert STATUS_MAPPING["invoiced"]["default_eligibility"] == "cannot_self_cancel"


def test_classify_flows_report_integrity():
    """Kiểm tra báo cáo JSON và các chỉ số cốt lõi."""
    assert REPORT_JSON.exists(), "Chưa tạo tệp báo cáo JSON phân loại luồng"
    with REPORT_JSON.open(encoding="utf-8") as f:
        data = json.load(f)

    assert data["total_orders"] == 99441
    status_dist = data["status_distribution"]
    assert sum(status_dist.values()) == 99441

    counts = data["flow_counts"]
    assert counts["lookup_all"] == 99441
    assert (
        counts["self_service_cancel_eligible"] == 303
    )  # approved (2) + processing (301)
    assert counts["canceled_refund_eligible"] == 459  # canceled matched money
    assert counts["needs_review_money_mismatch"] == 576  # 576 mismatched from M0-05
    assert counts["needs_review_missing_items"] == 775  # 775 missing items from M0-05
    assert counts["needs_review_missing_payments"] == 1  # 1 missing payments from M0-05

    assert len(data["synthetic_scenario_requirements"]) >= 7


def test_data_flows_documentation_exists():
    """Kiểm tra tệp tài liệu docs/data-flows.md đã được tạo."""
    assert DOC_MD.exists()
    content = DOC_MD.read_text(encoding="utf-8")
    assert "M0-07" in content
    assert "99.441" in content
    assert "needs_review" in content
    assert "source_type=synthetic" in content
