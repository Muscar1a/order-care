"""Unit tests for M2-04 policy corpus loading and RAG retrieval — PRD §6.2, FR-06."""

from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock

import pytest

from order_care.db.models import PolicyClause, PolicyRelease
from order_care.policies.embeddings import EmbeddingService
from order_care.policies.schemas import PolicySearchQuery
from order_care.policies.service import (
    get_clause_by_id,
    load_corpus_into_db,
    search_policies,
)


def _make_mock_clause(
    clause_id: str,
    topic: str,
    rule_id: str,
    title: str,
    text_content: str,
    language: str = "vi",
    version: str = "DEMO-1.0",
    embedding_service: EmbeddingService | None = None,
) -> tuple[PolicyClause, PolicyRelease]:
    emb_service = embedding_service or EmbeddingService(api_key=None)
    vec = emb_service._generate_mock_vector(text_content)

    release = MagicMock(spec=PolicyRelease)
    release.release_id = f"rel_{version.lower().replace('.', '_')}"
    release.version = version
    release.effective_from = datetime(2016, 1, 1, 0, 0, 0, tzinfo=timezone.utc)
    release.effective_to = datetime(2018, 12, 31, 23, 59, 59, tzinfo=timezone.utc)

    clause = MagicMock(spec=PolicyClause)
    clause.clause_pk = f"{version}_{clause_id}_{language}"
    clause.clause_id = clause_id
    clause.rule_id = rule_id
    clause.topic = topic
    clause.language = language
    clause.title = title
    clause.text_content = text_content
    clause.embedding = vec
    clause.release = release
    return clause, release


@pytest.mark.anyio
async def test_load_corpus_into_db_success():
    """Kiểm tra nạp toàn bộ 19 điều khoản x 2 ngôn ngữ vào cơ sở dữ liệu."""
    session = AsyncMock()
    session.add = MagicMock()
    # Chưa có release hay clause nào trong DB
    session.get.return_value = None

    emb_service = EmbeddingService(api_key=None)
    total_loaded = await load_corpus_into_db(
        session,
        embedding_service=emb_service,
    )

    # 19 điều khoản trong policy_corpus.json x 2 ngôn ngữ (vi, en) = 38 bản ghi
    assert total_loaded == 38
    assert session.add.call_count == 39  # 1 PolicyRelease + 38 PolicyClause
    session.flush.assert_awaited()


@pytest.mark.anyio
async def test_load_corpus_into_db_idempotent():
    """Kiểm tra nạp lại không tạo bản ghi trùng lặp."""
    session = AsyncMock()
    session.add = MagicMock()
    # Giả lập đã tồn tại release và clause
    existing_mock = MagicMock()
    session.get.return_value = existing_mock

    emb_service = EmbeddingService(api_key=None)
    total_loaded = await load_corpus_into_db(
        session,
        embedding_service=emb_service,
    )

    assert total_loaded == 0
    session.add.assert_not_called()


@pytest.mark.anyio
async def test_search_policies_semantic_ranking():
    """Kiểm tra sắp xếp theo độ tương đồng ngữ nghĩa."""
    emb_service = MagicMock(spec=EmbeddingService)

    # Vector định hướng: query hướng về [1.0, 0.0, ...], c1 tương đồng cao hơn c2
    v_query = [1.0] + [0.0] * 767
    v_c1 = [0.9] + [0.1] * 767  # Dot product = 0.9
    v_c2 = [0.2] + [0.8] * 767  # Dot product = 0.2

    emb_service.get_embedding = AsyncMock(return_value=v_query)

    c1, r1 = _make_mock_clause(
        clause_id="CANC-01",
        topic="cancellation",
        rule_id="POL-03",
        title="Hủy đơn khi chưa bàn giao vận chuyển",
        text_content="Khách hàng được quyền yêu cầu hủy đơn hàng...",
        language="vi",
    )
    c1.embedding = v_c1

    c2, r2 = _make_mock_clause(
        clause_id="REF-01",
        topic="refund",
        rule_id="POL-04",
        title="Đề nghị hoàn tiền khi hàng bị hư hỏng",
        text_content="Khách hàng nhận hàng bị lỗi được đề nghị hoàn tiền...",
        language="vi",
    )
    c2.embedding = v_c2

    session = AsyncMock()
    mock_res = MagicMock()
    mock_res.all.return_value = [(c2, r2), (c1, r1)]
    session.execute.return_value = mock_res

    query = PolicySearchQuery(
        query="Tôi muốn hủy đơn hàng chưa giao",
        language="vi",
        version="DEMO-1.0",
        limit=5,
    )

    results = await search_policies(session, query, embedding_service=emb_service)

    assert len(results) == 2
    assert results[0].clause_id == "CANC-01"
    assert results[0].score == 0.9
    assert results[1].clause_id == "REF-01"
    assert results[1].score == 0.2


@pytest.mark.anyio
async def test_search_policies_language_filter():
    """Kiểm tra lọc chính xác ngôn ngữ vi / en."""
    emb_service = EmbeddingService(api_key=None)

    c_en, r_en = _make_mock_clause(
        clause_id="CANC-01",
        topic="cancellation",
        rule_id="POL-03",
        title="Cancellation before dispatch",
        text_content="Customers can request cancellation if order is not yet shipped.",
        language="en",
        embedding_service=emb_service,
    )

    session = AsyncMock()
    mock_res = MagicMock()
    mock_res.all.return_value = [(c_en, r_en)]
    session.execute.return_value = mock_res

    query = PolicySearchQuery(
        query="Cancel order before shipping",
        language="en",
        version="DEMO-1.0",
        limit=5,
    )

    results = await search_policies(session, query, embedding_service=emb_service)

    assert len(results) == 1
    assert results[0].language == "en"
    assert results[0].title == "Cancellation before dispatch"


@pytest.mark.anyio
async def test_search_policies_limit_capped_at_five():
    """Kiểm tra giới hạn tối đa 5 điều khoản theo PRD FR-06."""
    emb_service = EmbeddingService(api_key=None)

    rows = []
    for i in range(10):
        c, r = _make_mock_clause(
            clause_id=f"CLAUSE-{i:02d}",
            topic="general",
            rule_id="POL-01",
            title=f"Tiêu đề {i}",
            text_content=f"Nội dung điều khoản {i}",
            language="vi",
            embedding_service=emb_service,
        )
        rows.append((c, r))

    session = AsyncMock()
    mock_res = MagicMock()
    mock_res.all.return_value = rows
    session.execute.return_value = mock_res

    query = PolicySearchQuery(
        query="Điều khoản chính sách chung",
        language="vi",
        version="DEMO-1.0",
        limit=5,
    )

    results = await search_policies(session, query, embedding_service=emb_service)
    assert len(results) == 5

    # Thử yêu cầu limit=2
    query2 = PolicySearchQuery(
        query="Điều khoản chính sách chung",
        language="vi",
        version="DEMO-1.0",
        limit=2,
    )
    results2 = await search_policies(session, query2, embedding_service=emb_service)
    assert len(results2) == 2


@pytest.mark.anyio
async def test_search_policies_empty_query_returns_empty():
    """Kiểm tra truy vấn rỗng trả danh sách rỗng không tốn tài nguyên."""
    session = AsyncMock()
    query = PolicySearchQuery(query="   ", language="vi")
    results = await search_policies(session, query)
    assert results == []
    session.execute.assert_not_called()


@pytest.mark.anyio
async def test_get_clause_by_id():
    """Kiểm tra đọc chính xác một điều khoản bằng ID và phiên bản."""
    emb_service = EmbeddingService(api_key=None)
    c, r = _make_mock_clause(
        clause_id="STAT-01",
        topic="order_status",
        rule_id="POL-02",
        title="Ý nghĩa các trạng thái chuẩn hóa",
        text_content="Hệ thống chuẩn hóa đơn hàng thành các trạng thái...",
        language="vi",
        version="DEMO-1.0",
        embedding_service=emb_service,
    )

    session = AsyncMock()
    mock_res = MagicMock()
    mock_res.first.return_value = (c, r)
    session.execute.return_value = mock_res

    clause = await get_clause_by_id(session, version="DEMO-1.0", clause_id="STAT-01", language="vi")
    assert clause is not None
    assert clause.clause_id == "STAT-01"
    assert clause.rule_id == "POL-02"
    assert clause.score == 1.0


@pytest.mark.anyio
async def test_get_clause_by_id_not_found():
    """Kiểm tra đọc điều khoản không tồn tại trả None."""
    session = AsyncMock()
    mock_res = MagicMock()
    mock_res.first.return_value = None
    session.execute.return_value = mock_res

    clause = await get_clause_by_id(session, version="DEMO-1.0", clause_id="NON_EXISTENT", language="vi")
    assert clause is None
