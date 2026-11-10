"""Kiểm thử tập dữ liệu phát triển (M0-15) và bộ nghiệm thu độc lập khóa trước (M0-16)."""

import hashlib
import json
from pathlib import Path

import pytest

from scripts.build_evaluation_sets import (
    ACCEPTANCE_JSON_PATH,
    ACCEPTANCE_MANIFEST_PATH,
    DEV_JSON_PATH,
)

ROOT = Path(__file__).resolve().parents[1]


def test_dev_set_size_and_fast_suite_composition():
    """Tập phát triển có ít nhất 100 ca; bộ nhanh có đúng 20 ca với phân bổ chính xác."""
    assert DEV_JSON_PATH.exists(), "Thiếu tệp dev_cases.json"
    with DEV_JSON_PATH.open(encoding="utf-8") as f:
        data = json.load(f)

    cases = data["cases"]
    assert len(cases) >= 100, f"Tổng số ca phát triển {len(cases)} < 100"

    fast_cases = [c for c in cases if c.get("is_fast_suite") is True]
    assert len(fast_cases) == 20, f"Số ca nhanh {len(fast_cases)} != 20"

    # Phân bổ bộ 20 ca nhanh: 3 chính sách, 3 tra cứu, 3 giao trễ, 3 hủy, 4 hoàn/duyệt, 4 quyền/lỗi
    fast_cat_counts = {}
    for fc in fast_cases:
        cat = fc["category"]
        fast_cat_counts[cat] = fast_cat_counts.get(cat, 0) + 1

    assert fast_cat_counts.get("policy") == 3, (
        "Số ca chính sách trong bộ nhanh phải là 3"
    )
    assert fast_cat_counts.get("lookup") == 3, "Số ca tra cứu trong bộ nhanh phải là 3"
    assert fast_cat_counts.get("late_delivery") == 3, (
        "Số ca giao trễ trong bộ nhanh phải là 3"
    )
    assert fast_cat_counts.get("cancel") == 3, "Số ca hủy trong bộ nhanh phải là 3"
    assert fast_cat_counts.get("refund_approval") == 4, (
        "Số ca hoàn tiền/duyệt trong bộ nhanh phải là 4"
    )
    assert fast_cat_counts.get("auth_error") == 4, (
        "Số ca quyền/lỗi trong bộ nhanh phải là 4"
    )


def test_acceptance_set_locked_exact_distribution():
    """Khóa bộ 200 ca nghiệm thu độc lập với đúng 140 ca Việt, 60 ca Anh và phân bổ 30/35/25/25/35/50."""
    assert ACCEPTANCE_JSON_PATH.exists(), "Thiếu tệp acceptance_cases.json"
    assert ACCEPTANCE_MANIFEST_PATH.exists(), "Thiếu tệp acceptance_manifest.json"

    with ACCEPTANCE_JSON_PATH.open(encoding="utf-8") as f:
        raw_text = f.read()
        data = json.loads(raw_text)

    # Kiểm tra mã băm khóa bộ nghiệm thu
    computed_hash = hashlib.sha256(ACCEPTANCE_JSON_PATH.read_bytes()).hexdigest()
    with ACCEPTANCE_MANIFEST_PATH.open(encoding="utf-8") as f:
        manifest = json.load(f)

    assert manifest["sha256"] == computed_hash, (
        "Mã băm SHA-256 của acceptance_cases.json không khớp bản kê khóa!"
    )
    assert manifest["lock_status"] == "LOCKED"

    cases = data["cases"]
    assert len(cases) == 200, f"Tổng số ca nghiệm thu {len(cases)} != 200"

    # Phân bổ ngôn ngữ: 140 tiếng Việt, 60 tiếng Anh
    vi_count = sum(1 for c in cases if c["language"] == "vi")
    en_count = sum(1 for c in cases if c["language"] == "en")
    assert vi_count == 140, f"Số ca tiếng Việt {vi_count} != 140"
    assert en_count == 60, f"Số ca tiếng Anh {en_count} != 60"

    # Phân bổ nhóm chính: 30/35/25/25/35/50
    cat_counts = {}
    for c in cases:
        cat = c["category"]
        cat_counts[cat] = cat_counts.get(cat, 0) + 1

    assert cat_counts["policy"] == 30, f"Hỏi chính sách {cat_counts['policy']} != 30"
    assert cat_counts["lookup"] == 35, f"Tra cứu {cat_counts['lookup']} != 35"
    assert cat_counts["late_delivery"] == 25, (
        f"Giao trễ {cat_counts['late_delivery']} != 25"
    )
    assert cat_counts["cancel"] == 25, f"Hủy đơn {cat_counts['cancel']} != 25"
    assert cat_counts["refund_approval"] == 35, (
        f"Hoàn tiền và duyệt {cat_counts['refund_approval']} != 35"
    )
    assert cat_counts["auth_error"] == 50, (
        f"Quyền, cạnh tranh và lỗi {cat_counts['auth_error']} != 50"
    )


def test_acceptance_cases_structure_integrity():
    """Mỗi ca nghiệm thu phải có dữ liệu đầu, hành động và trạng thái cuối mong đợi (PRD §16.2)."""
    with ACCEPTANCE_JSON_PATH.open(encoding="utf-8") as f:
        data = json.load(f)

    for c in data["cases"]:
        assert "case_id" in c
        assert "category" in c
        assert "language" in c
        assert "initial_state" in c
        assert "user_turns" in c and len(c["user_turns"]) > 0
        assert "expected_policy_clauses" in c
        assert "expected_tools_allowed" in c
        assert "expected_tools_prohibited" in c
        assert "expected_final_state" in c
        assert "scoring_rules" in c


def test_case_inputs_keep_money_and_references_consistent():
    for filename in (DEV_JSON_PATH, ACCEPTANCE_JSON_PATH):
        data = json.loads(filename.read_text(encoding="utf-8"))
        for case in data["cases"]:
            state = case["initial_state"]
            ids = {o["order_id"] for o in state["orders"]}
            assert all(r["order_id"] in ids for r in state["items"] + state["payments"])
            for order in state["orders"]:
                payments = [
                    p for p in state["payments"] if p["order_id"] == order["order_id"]
                ]
                items = [
                    i for i in state["items"] if i["order_id"] == order["order_id"]
                ]
                total = (
                    sum(p["payment_value_centavos"] for p in payments)
                    if payments
                    else None
                )
                assert total == order["paid_total_centavos"]
                assert (
                    sum(
                        i["price_centavos"] + i["freight_value_centavos"] for i in items
                    )
                    == order["items_total_centavos"] + order["freight_total_centavos"]
                )
                if order["money_matched"]:
                    assert (
                        total
                        == order["items_total_centavos"]
                        + order["freight_total_centavos"]
                    )
            final = case["expected_final_state"]
            if final["execution_occurred"]:
                assert case["approver_actions"]
                assert final["action_request_status"] == "approved"
                assert final["execution_status"] == "simulated_succeeded"
                assert final["refund_total_centavos"] > 0


def test_generator_refuses_to_replace_a_changed_lock(tmp_path, monkeypatch):
    from scripts import build_evaluation_sets as builder

    case_path, manifest_path = tmp_path / "acceptance.json", tmp_path / "manifest.json"
    case_path.write_text("changed without relock", encoding="utf-8")
    manifest_path.write_text(json.dumps({"sha256": "original hash"}), encoding="utf-8")
    before = (case_path.read_bytes(), manifest_path.read_bytes())
    monkeypatch.setattr(builder, "ACCEPTANCE_JSON_PATH", case_path)
    monkeypatch.setattr(builder, "ACCEPTANCE_MANIFEST_PATH", manifest_path)
    monkeypatch.setattr(builder, "DEV_JSON_PATH", tmp_path / "dev.json")
    monkeypatch.setattr("sys.argv", ["build_evaluation_sets.py"])
    with pytest.raises(SystemExit) as error:
        builder.main()
    assert error.value.code == 2
    assert (case_path.read_bytes(), manifest_path.read_bytes()) == before
    assert not (tmp_path / "dev.json").exists()
