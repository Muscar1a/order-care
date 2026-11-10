"""Kiểm thử tính phân tách dữ liệu phát triển và nghiệm thu — M0-17."""

import json
from pathlib import Path

from scripts.build_evaluation_sets import build_acceptance_set, build_dev_set
from scripts.verify_dataset_split import verify_split

ROOT = Path(__file__).resolve().parents[1]


def test_strict_dataset_split_isolation():
    """Bộ phát triển và bộ nghiệm thu phải tách biệt 100%, không trùng đơn, khách hay rò rỉ vào demo/RAG."""
    res = verify_split()
    assert res["dev_cases_count"] >= 100
    assert res["acc_cases_count"] == 200
    assert res["customer_overlap_count"] == 0, (
        "Trùng lặp khách hàng giữa tập dev và acceptance!"
    )
    assert res["order_overlap_count"] == 0, (
        "Trùng lặp đơn hàng giữa tập dev và acceptance!"
    )
    assert res["case_id_overlap_count"] == 0, (
        "Trùng lặp mã ca giữa tập dev và acceptance!"
    )
    assert res["acc_in_demo_count"] == 0, "Đơn nghiệm thu bị rò rỉ vào kịch bản demo!"
    assert res["leaked_in_rag_count"] == 0, (
        "Ca nghiệm thu bị rò rỉ vào kho tri thức RAG!"
    )
    assert res["is_split_clean"] is True
    assert res["template_group_overlap_count"] == 0
    assert res["scenario_group_overlap_count"] == 0
    assert res["prompt_overlap_count"] == 0


def test_split_rejects_shared_template_with_distinct_ids(tmp_path):
    dev, acceptance = build_dev_set(), build_acceptance_set()
    acceptance["cases"][0]["template_group_id"] = dev["cases"][0]["template_group_id"]
    dev_path, acc_path = tmp_path / "dev.json", tmp_path / "acc.json"
    dev_path.write_text(json.dumps(dev), encoding="utf-8")
    acc_path.write_text(json.dumps(acceptance), encoding="utf-8")
    result = verify_split(dev_path, acc_path)
    assert result["customer_overlap_count"] == 0
    assert result["template_group_overlap_count"] == 1
    assert result["is_split_clean"] is False


def test_split_rejects_policy_question_leak_without_case_id(tmp_path):
    acceptance = build_acceptance_set()
    question = acceptance["cases"][0]["user_turns"][0]["message"]
    corpus = tmp_path / "corpus.json"
    corpus.write_text(
        json.dumps({"example_question": question}, ensure_ascii=False), encoding="utf-8"
    )
    result = verify_split(policies_dir=tmp_path)
    assert result["leaked_in_rag_count"] > 0
    assert result["is_split_clean"] is False
