"""Kiểm thử kho tài liệu chính sách Amazon (AMAZON-1.0) song ngữ và các dịch vụ truy xuất."""

import json
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock
import pytest

from order_care.policies.schemas import PolicyClauseOutput, PolicySearchQuery
from order_care.policies.service import (
    format_policy_citation,
    verify_policy_citation,
)

ROOT = Path(__file__).resolve().parents[1]
POLICIES_DIR = ROOT / "data" / "policies"
CORPUS_PATH = POLICIES_DIR / "policy_corpus.json"

EXPECTED_TOPICS = {
    "returns",
    "refunds",
    "shipping_and_delivery",
    "package_exceptions",
    "seller_marketplace",
    "order_management_and_terms",
}


def test_amazon_policy_corpus_structure():
    """Tệp policy_corpus.json có cấu trúc hợp lệ và chứa ít nhất 60 điều khoản AMAZON-1.0."""
    assert CORPUS_PATH.exists(), f"Thiếu tệp: {CORPUS_PATH}"

    with CORPUS_PATH.open(encoding="utf-8") as f:
        corpus = json.load(f)

    assert corpus["policy_version"] == "AMAZON-1.0"
    clauses = [c for c in corpus["clauses"] if c.get("policy_version") == "AMAZON-1.0"]
    assert len(clauses) >= 60

    found_topics = set()
    for c in clauses:
        assert c["clause_id"].startswith("AMZ-")
        assert c["rule_ref"].startswith("POL-AMZ-")
        assert c["document_id"] in EXPECTED_TOPICS
        found_topics.add(c["document_id"])

        assert len(c["title_vi"].strip()) > 0
        assert len(c["title_en"].strip()) > 0
        assert len(c["text_vi"].strip()) >= 20
        assert len(c["text_en"].strip()) >= 20
        assert "effective_from" in c
        assert "effective_to" in c

    assert found_topics == EXPECTED_TOPICS


def test_amazon_markdown_files_exist_and_clean():
    """Tất cả các điều khoản đều có tệp Markdown tương ứng ở vi/ và en/, không chứa mã băm hash thừa."""
    vi_dir = POLICIES_DIR / "vi"
    en_dir = POLICIES_DIR / "en"
    assert vi_dir.exists()
    assert en_dir.exists()

    with CORPUS_PATH.open(encoding="utf-8") as f:
        corpus = json.load(f)

    amazon_clauses = [c for c in corpus["clauses"] if c.get("policy_version") == "AMAZON-1.0"]
    for c in amazon_clauses:
        cid = c["clause_id"]
        vi_file = vi_dir / f"{cid}.md"
        en_file = en_dir / f"{cid}.md"

        assert vi_file.exists(), f"Thiếu tệp tiếng Việt: {vi_file}"
        assert en_file.exists(), f"Thiếu tệp tiếng Anh: {en_file}"

        vi_content = vi_file.read_text(encoding="utf-8")
        en_content = en_file.read_text(encoding="utf-8")

        # Đảm bảo không chứa chuỗi mã băm hash thừa
        assert "SHA-256" not in vi_content
        assert "Mã băm" not in vi_content
        assert "SHA-256" not in en_content


def test_amazon_policy_core_clauses_content():
    """Văn bản chính sách chứa các quy tắc mốc thời gian cốt lõi của Amazon."""
    with CORPUS_PATH.open(encoding="utf-8") as f:
        corpus = json.load(f)

    clause_map = {c["clause_id"]: c for c in corpus["clauses"]}

    # AMZ-RET-STD-30D: Đổi trả tiêu chuẩn 30 ngày
    assert "AMZ-RET-STD-30D" in clause_map
    c_ret = clause_map["AMZ-RET-STD-30D"]
    assert "30 ngày" in c_ret["text_vi"]
    assert "30 days" in c_ret["text_en"]

    # AMZ-RET-ELEC-15D: Đồ điện tử 15 ngày
    assert "AMZ-RET-ELEC-15D" in clause_map
    c_elec = clause_map["AMZ-RET-ELEC-15D"]
    assert "15 ngày" in c_elec["text_vi"]
    assert "15-day" in c_elec["text_en"] or "15 days" in c_elec["text_en"]

    # AMZ-SHIP-LATE-48H: Báo trễ quá 48 giờ
    assert "AMZ-SHIP-LATE-48H" in clause_map
    c_late = clause_map["AMZ-SHIP-LATE-48H"]
    assert "48 giờ" in c_late["text_vi"]
    assert "48 hours" in c_late["text_en"]

    # AMZ-REF-TIME-CARD: Thời gian hoàn thẻ
    assert "AMZ-REF-TIME-CARD" in clause_map
    c_card = clause_map["AMZ-REF-TIME-CARD"]
    assert "ngày làm việc" in c_card["text_vi"] or "ngày" in c_card["text_vi"]
    assert "business days" in c_card["text_en"] or "days" in c_card["text_en"]


def test_amazon_policy_schemas_defaults():
    """Kiểm tra cấu hình mặc định của PolicySearchQuery đồng bộ với AMAZON-1.0."""
    query = PolicySearchQuery(query="Chính sách đổi trả")
    assert query.version == "AMAZON-1.0"
    assert query.language == "vi"
    assert query.limit == 5

    # Kiểm tra giới hạn độ dài truy vấn
    with pytest.raises(ValueError):
        PolicySearchQuery(query="")

    with pytest.raises(ValueError):
        PolicySearchQuery(query="hợp lệ", limit=0)

    with pytest.raises(ValueError):
        PolicySearchQuery(query="hợp lệ", limit=10)


def test_amazon_policy_citation_formatting():
    """Kiểm tra định dạng trích dẫn điều khoản tạo đúng liên kết Markdown."""
    clause = PolicyClauseOutput(
        clause_id="AMZ-RET-STD-30D",
        rule_id="POL-AMZ-RET-01",
        topic="returns",
        language="vi",
        title="Thời hạn đổi trả tiêu chuẩn 30 ngày",
        text_content="Khách hàng được quyền đổi trả hàng trong 30 ngày.",
        policy_version="AMAZON-1.0",
        effective_from=datetime(2026, 1, 1, tzinfo=timezone.utc),
        effective_to=datetime(2030, 12, 31, tzinfo=timezone.utc),
        score=0.95,
    )
    citation = format_policy_citation(clause)
    assert "[AMZ-RET-STD-30D:" in citation
    assert "/policies/AMAZON-1.0/clauses/AMZ-RET-STD-30D" in citation


@pytest.mark.anyio
async def test_amazon_verify_policy_citation_logic():
    """Kiểm tra dịch vụ xác thực nguồn trích chính sách với điều khoản hợp lệ và không hợp lệ."""
    mock_session = AsyncMock()

    sample_clause = PolicyClauseOutput(
        clause_id="AMZ-RET-STD-30D",
        rule_id="POL-AMZ-RET-01",
        topic="returns",
        language="vi",
        title="Thời hạn đổi trả tiêu chuẩn 30 ngày",
        text_content="Nội dung điều khoản.",
        policy_version="AMAZON-1.0",
        effective_from=datetime(2026, 1, 1, tzinfo=timezone.utc),
        effective_to=datetime(2030, 12, 31, tzinfo=timezone.utc),
        score=1.0,
    )

    # 1. Trường hợp tìm thấy điều khoản
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(
            "order_care.policies.service.get_clause_by_id",
            AsyncMock(return_value=sample_clause),
        )
        res = await verify_policy_citation(
            session=mock_session,
            version="AMAZON-1.0",
            clause_id="AMZ-RET-STD-30D",
            language="vi",
        )
        assert res.is_valid is True
        assert res.needs_review is False
        assert res.clause_id == "AMZ-RET-STD-30D"
        assert res.policy_version == "AMAZON-1.0"
        assert res.clause is not None

    # 2. Trường hợp điều khoản không tồn tại
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(
            "order_care.policies.service.get_clause_by_id",
            AsyncMock(return_value=None),
        )
        res = await verify_policy_citation(
            session=mock_session,
            version="AMAZON-1.0",
            clause_id="NON_EXISTENT",
            language="vi",
        )
        assert res.is_valid is False
        assert res.needs_review is True
        assert "ERR_POLICY_CLAUSE_MISSING" in res.reason
