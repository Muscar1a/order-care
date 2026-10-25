"""Kiểm thử tính phân tách dữ liệu phát triển và nghiệm thu — M0-17."""

from pathlib import Path
import pytest
from scripts.verify_dataset_split import verify_split

ROOT = Path(__file__).resolve().parents[1]


def test_strict_dataset_split_isolation():
    """Bộ phát triển và bộ nghiệm thu phải tách biệt 100%, không trùng đơn, khách hay rò rỉ vào demo/RAG."""
    res = verify_split()
    assert res["dev_cases_count"] >= 100
    assert res["acc_cases_count"] == 200
    assert res["customer_overlap_count"] == 0, "Trùng lặp khách hàng giữa tập dev và acceptance!"
    assert res["order_overlap_count"] == 0, "Trùng lặp đơn hàng giữa tập dev và acceptance!"
    assert res["case_id_overlap_count"] == 0, "Trùng lặp mã ca giữa tập dev và acceptance!"
    assert res["acc_in_demo_count"] == 0, "Đơn nghiệm thu bị rò rỉ vào kịch bản demo!"
    assert res["leaked_in_rag_count"] == 0, "Ca nghiệm thu bị rò rỉ vào kho tri thức RAG!"
    assert res["is_split_clean"] is True
