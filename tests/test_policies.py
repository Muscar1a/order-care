"""Kiểm thử kho 8 tài liệu chính sách Việt/Anh và đối soát quy tắc máy đọc được — M0-12."""

import hashlib
import json
from pathlib import Path
import pytest
from scripts.build_policies import (
    POLICY_DOCUMENTS,
    POLICIES_DIR,
    RULES_JSON_PATH,
    compute_sha256,
)

ROOT = Path(__file__).resolve().parents[1]


def test_mandatory_eight_policy_documents_exist():
    """Đủ 8 tài liệu theo PRD §7.1 cho cả tiếng Việt và tiếng Anh."""
    expected_doc_ids = [
        "access_and_verification",
        "order_status",
        "shipping_and_delivery",
        "cancellation",
        "refund",
        "returns_and_defects",
        "approval_and_processing",
        "complaints_and_handoff",
    ]
    assert len(POLICY_DOCUMENTS) == 8
    assert [d["doc_id"] for d in POLICY_DOCUMENTS] == expected_doc_ids

    vi_dir = POLICIES_DIR / "vi"
    en_dir = POLICIES_DIR / "en"
    assert vi_dir.exists()
    assert en_dir.exists()

    for doc_id in expected_doc_ids:
        vi_file = vi_dir / f"{doc_id}.md"
        en_file = en_dir / f"{doc_id}.md"
        assert vi_file.exists(), f"Thiếu tài liệu tiếng Việt: {doc_id}.md"
        assert en_file.exists(), f"Thiếu tài liệu tiếng Anh: {doc_id}.md"


def test_common_clause_ids_and_hash_integrity():
    """Tài liệu tiếng Việt và tiếng Anh dùng chung clause_id và khớp mã băm SHA-256."""
    corpus_file = POLICIES_DIR / "policy_corpus.json"
    assert corpus_file.exists(), "Thiếu tệp JSON kho chính sách"

    with corpus_file.open(encoding="utf-8") as f:
        corpus = json.load(f)

    clauses = corpus["clauses"]
    assert len(clauses) >= 16

    for c in clauses:
        # Băm tiếng Việt
        assert compute_sha256(c["text_vi"]) == c["sha256_vi"]
        # Băm tiếng Anh
        assert compute_sha256(c["text_en"]) == c["sha256_en"]
        # Có thông tin phiên bản và hiệu lực
        assert c["policy_version"] == "DEMO-1.0"
        rules = json.loads(RULES_JSON_PATH.read_text(encoding="utf-8"))
        assert c["effective_from"] == rules["effective_from"]
        assert c["effective_to"] == rules["effective_to"]


def test_policy_text_aligns_with_demo1_rules():
    """Kiểm tra văn bản chính sách khớp với quy tắc máy đọc được DEMO-1."""
    corpus_file = POLICIES_DIR / "policy_corpus.json"
    with corpus_file.open(encoding="utf-8") as f:
        corpus = json.load(f)

    clause_map = {c["clause_id"]: c for c in corpus["clauses"]}

    # REF-01 phải có mốc 7 ngày và centavo
    ref_01 = clause_map["REF-01"]
    assert "7 ngày" in ref_01["text_vi"]
    assert "7 days" in ref_01["text_en"]
    assert "centavo" in ref_01["text_vi"].lower()
    assert "centavo" in ref_01["text_en"].lower()

    # APP-01 phải có 15 phút xác nhận và 24 giờ duyệt
    app_01 = clause_map["APP-01"]
    assert "15 phút" in app_01["text_vi"]
    assert "15 minutes" in app_01["text_en"]
    assert "24 giờ" in app_01["text_vi"]
    assert "24 hours" in app_01["text_en"]

    # CANC-01 phải bao gồm các trạng thái created, approved, processing
    canc_01 = clause_map["CANC-01"]
    for st in ["created", "approved", "processing"]:
        assert st in canc_01["text_vi"]
        assert st in canc_01["text_en"]
    assert "người duyệt" in canc_01["text_vi"]
    assert "human approval" in canc_01["text_en"]
