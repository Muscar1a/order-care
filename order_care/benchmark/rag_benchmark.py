"""Pillar 1: RAG & Policy Retrieval Benchmark for AMAZON-1.0 — PRD §15.2, FR-06."""

import time
from dataclasses import dataclass

from sqlalchemy.ext.asyncio import AsyncSession

from order_care.benchmark.schemas import BenchmarkMetric, PillarResult
from order_care.policies.embeddings import EmbeddingService
from order_care.policies.schemas import PolicySearchQuery
from order_care.policies.service import search_policies


@dataclass
class RAGBenchmarkQuery:
    query: str
    language: str
    expected_clause_id: str
    category: str


# 24 diverse, bilingual test queries covering all 6 AMAZON-1.0 policy domains
RAG_TEST_QUERIES: list[RAGBenchmarkQuery] = [
    # 1. Returns
    RAGBenchmarkQuery(
        query="Thời hạn đổi trả hàng tiêu chuẩn 30 ngày áp dụng thế nào?",
        language="vi",
        expected_clause_id="AMZ-RET-STD-30D",
        category="returns",
    ),
    RAGBenchmarkQuery(
        query="What is the standard return window for purchases on the marketplace?",
        language="en",
        expected_clause_id="AMZ-RET-STD-30D",
        category="returns",
    ),
    RAGBenchmarkQuery(
        query="Mua đồ công nghệ và máy vi tính thì được trả hàng trong bao lâu?",
        language="vi",
        expected_clause_id="AMZ-RET-ELEC-15D",
        category="returns",
    ),
    RAGBenchmarkQuery(
        query="Khung thời gian đổi trả mở rộng mùa lễ hội cuối năm áp dụng đến ngày nào?",
        language="vi",
        expected_clause_id="AMZ-RET-HOLIDAY",
        category="returns",
    ),
    RAGBenchmarkQuery(
        query="Are items purchased during the holiday season eligible for extended returns?",
        language="en",
        expected_clause_id="AMZ-RET-HOLIDAY",
        category="returns",
    ),
    RAGBenchmarkQuery(
        query="Đổi trả miễn phí cho mặt hàng thời trang quần áo và giày dép",
        language="vi",
        expected_clause_id="AMZ-RET-APPAREL-SHOES",
        category="returns",
    ),
    # 2. Refunds
    RAGBenchmarkQuery(
        query="Tiền hoàn qua thẻ tín dụng mất bao nhiêu ngày mới về tài khoản ngân hàng?",
        language="vi",
        expected_clause_id="AMZ-REF-TIME-CARD",
        category="refunds",
    ),
    RAGBenchmarkQuery(
        query="How long does it take for a credit card refund to process back to my bank?",
        language="en",
        expected_clause_id="AMZ-REF-TIME-CARD",
        category="refunds",
    ),
    RAGBenchmarkQuery(
        query="Thời hạn hoàn tiền qua thẻ quà tặng Amazon Gift Card",
        language="vi",
        expected_clause_id="AMZ-REF-TIME-GIFT",
        category="refunds",
    ),
    RAGBenchmarkQuery(
        query="Refund processing timeframe for Amazon Gift Card balances",
        language="en",
        expected_clause_id="AMZ-REF-TIME-GIFT",
        category="refunds",
    ),
    RAGBenchmarkQuery(
        query="Hoàn cước phí vận chuyển khi lỗi phát sinh từ hệ thống giao vận",
        language="vi",
        expected_clause_id="AMZ-REF-SHIP-FEE",
        category="refunds",
    ),
    # 3. Shipping & Delivery
    RAGBenchmarkQuery(
        query="Thời hạn 30 ngày để khiếu nại giao trễ sau khi quá hạn 48 giờ",
        language="vi",
        expected_clause_id="AMZ-SHIP-LATE-30D",
        category="shipping",
    ),
    RAGBenchmarkQuery(
        query="What is the timeframe to file a claim if my package is delayed after 48 hours?",
        language="en",
        expected_clause_id="AMZ-SHIP-LATE-30D",
        category="shipping",
    ),
    RAGBenchmarkQuery(
        query="Kiện hàng có thể gửi tại tủ khóa thông minh Hub Locker trong mấy ngày?",
        language="vi",
        expected_clause_id="AMZ-SHIP-LOCKER-3D",
        category="shipping",
    ),
    RAGBenchmarkQuery(
        query="Xử lý giao trễ do thời tiết xấu hoặc thiên tai bất khả kháng",
        language="vi",
        expected_clause_id="AMZ-SHIP-WEATHER-DELAY",
        category="shipping",
    ),
    # 4. Package Exceptions
    RAGBenchmarkQuery(
        query="Bảo hiểm rách vỡ và hư hỏng bao bì kiện hàng trong quá trình vận chuyển",
        language="vi",
        expected_clause_id="AMZ-EXC-DAMAGED-BOX",
        category="exceptions",
    ),
    RAGBenchmarkQuery(
        query="Package box was crushed and item damaged during carrier transit",
        language="en",
        expected_clause_id="AMZ-EXC-DAMAGED-BOX",
        category="exceptions",
    ),
    RAGBenchmarkQuery(
        query="Hệ thống báo đã giao thành công nhưng khách hàng chưa nhận được kiện hàng",
        language="vi",
        expected_clause_id="AMZ-EXC-MISSING-DEL",
        category="exceptions",
    ),
    RAGBenchmarkQuery(
        query="Kiện hàng bị giao nhầm sản phẩm hoặc nhận sai món đồ đã đặt",
        language="vi",
        expected_clause_id="AMZ-EXC-WRONG-ITEM",
        category="exceptions",
    ),
    # 5. Seller & Marketplace
    RAGBenchmarkQuery(
        query="Phạm vi bảo vệ của chương trình bảo đảm A-to-z Guarantee cho người mua",
        language="vi",
        expected_clause_id="AMZ-MKT-ATOZ-COVER",
        category="marketplace",
    ),
    RAGBenchmarkQuery(
        query="What is covered under the A-to-z Guarantee protection for buyers?",
        language="en",
        expected_clause_id="AMZ-MKT-ATOZ-COVER",
        category="marketplace",
    ),
    RAGBenchmarkQuery(
        query="Sàn xử lý thế nào khi phát hiện nhà bán đối tác bán hàng giả hàng nhái?",
        language="vi",
        expected_clause_id="AMZ-MKT-COUNTERFEIT",
        category="marketplace",
    ),
    # 6. Order Management & Terms
    RAGBenchmarkQuery(
        query="Khách hàng tự hủy đơn hàng trước khi chuyển trạng thái sang vận chuyển",
        language="vi",
        expected_clause_id="AMZ-ORD-CANCEL-PRE",
        category="orders",
    ),
    RAGBenchmarkQuery(
        query="Khóa tính năng tự hủy khi đơn hàng đã bàn giao vận chuyển",
        language="vi",
        expected_clause_id="AMZ-ORD-CANCEL-POST",
        category="orders",
    ),
]


async def run_rag_benchmark(
    session: AsyncSession,
    embedding_service: EmbeddingService | None = None,
    policy_version: str = "AMAZON-1.0",
) -> PillarResult:
    """Execute the RAG retrieval benchmark suite against Supabase pgvector."""
    emb_service = embedding_service or EmbeddingService()

    total_queries = len(RAG_TEST_QUERIES)
    hits_at_1 = 0
    recall_at_3 = 0
    recall_at_5 = 0
    reciprocal_ranks = []
    latencies_ms = []
    similarity_scores = []
    details = []

    for t_case in RAG_TEST_QUERIES:
        start = time.monotonic()
        query_obj = PolicySearchQuery(
            query=t_case.query,
            language=t_case.language,
            version=policy_version,
            limit=5,
        )
        results = await search_policies(
            session, query_obj, embedding_service=emb_service
        )
        latency = (time.monotonic() - start) * 1000
        latencies_ms.append(latency)

        retrieved_ids = [r.clause_id for r in results]
        rank = -1
        score = 0.0
        for idx, r in enumerate(results, start=1):
            if r.clause_id == t_case.expected_clause_id:
                rank = idx
                score = r.score
                break

        if rank == 1:
            hits_at_1 += 1
        if 1 <= rank <= 3:
            recall_at_3 += 1
        if 1 <= rank <= 5:
            recall_at_5 += 1
            reciprocal_ranks.append(1.0 / rank)
            similarity_scores.append(score)
        else:
            reciprocal_ranks.append(0.0)

        details.append(
            {
                "query": t_case.query,
                "expected": t_case.expected_clause_id,
                "rank": rank,
                "top_retrieved": retrieved_ids,
                "score": score,
                "latency_ms": round(latency, 2),
            }
        )

    hit_1_pct = (hits_at_1 / total_queries) * 100
    recall_3_pct = (recall_at_3 / total_queries) * 100
    recall_5_pct = (recall_at_5 / total_queries) * 100
    mrr = sum(reciprocal_ranks) / total_queries
    avg_latency = sum(latencies_ms) / total_queries
    avg_similarity = (
        sum(similarity_scores) / len(similarity_scores) if similarity_scores else 0.0
    )

    metrics = [
        BenchmarkMetric(
            name="Hit Rate @ 1",
            target=">= 70.0",
            actual=f"{hit_1_pct:.1f}",
            unit="%",
            passed=hit_1_pct >= 70.0,
            description="Tỷ lệ điều khoản đúng xuất hiện ngay vị trí đầu tiên (Top 1)",
        ),
        BenchmarkMetric(
            name="Recall @ 3",
            target=">= 85.0",
            actual=f"{recall_3_pct:.1f}",
            unit="%",
            passed=recall_3_pct >= 85.0,
            description="Tỷ lệ điều khoản đúng nằm trong Top 3 kết quả trả về",
        ),
        BenchmarkMetric(
            name="Recall @ 5",
            target=">= 90.0",
            actual=f"{recall_5_pct:.1f}",
            unit="%",
            passed=recall_5_pct >= 90.0,
            description="Tỷ lệ điều khoản đúng nằm trong Top 5 kết quả (PRD §15.2)",
        ),
        BenchmarkMetric(
            name="Mean Reciprocal Rank (MRR)",
            target=">= 0.75",
            actual=f"{mrr:.3f}",
            unit="điểm",
            passed=mrr >= 0.75,
            description="Chỉ số vị trí nghịch đảo trung bình của điều khoản chuẩn",
        ),
        BenchmarkMetric(
            name="Average Retrieval Latency",
            target="<= 150.0",
            actual=f"{avg_latency:.1f}",
            unit="ms",
            passed=avg_latency <= 150.0,
            description="Thời gian nhúng FastEmbed ONNX và truy vấn pgvector từ Supabase",
        ),
        BenchmarkMetric(
            name="Average Cosine Similarity",
            target=">= 0.65",
            actual=f"{avg_similarity:.3f}",
            unit="cosine",
            passed=avg_similarity >= 0.65,
            description="Độ tương đồng ngữ nghĩa trung bình của điều khoản trúng khớp",
        ),
    ]

    # Calculate overall pillar score
    weights = [0.30, 0.20, 0.25, 0.15, 0.10]
    sub_scores = [
        min(100.0, (hit_1_pct / 70.0) * 100),
        min(100.0, (recall_3_pct / 85.0) * 100),
        min(100.0, (recall_5_pct / 90.0) * 100),
        min(100.0, (mrr / 0.75) * 100),
        min(100.0, (150.0 / max(avg_latency, 1.0)) * 100),
    ]
    score = sum(w * s for w, s in zip(weights, sub_scores))
    all_passed = all(m.passed for m in metrics[:4])  # Core accuracy metrics must pass

    return PillarResult(
        pillar_name="RAG & Retrieval",
        score=round(score, 1),
        passed=all_passed,
        metrics=metrics,
        details=details,
    )
