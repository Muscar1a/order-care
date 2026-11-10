"""Pillar 4: Latency, Resource & Performance Benchmark — PRD §14, NFR-01 to NFR-03."""

import statistics
import time

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from order_care.benchmark.schemas import BenchmarkMetric, PillarResult
from order_care.db.models import Order, PolicyClause
from order_care.policies.embeddings import EmbeddingService


async def run_latency_benchmark(
    session: AsyncSession,
    embedding_service: EmbeddingService | None = None,
) -> PillarResult:
    """Execute latency, database, and embedding resource benchmarks."""
    emb_service = embedding_service or EmbeddingService()

    # 1. Benchmark in-process FastEmbed ONNX latency (10 runs)
    sample_texts = [
        "Khách hàng có thể trả lại hàng trong vòng 30 ngày kể từ ngày nhận hàng.",
        "Tiền hoàn sẽ được chuyển về tài khoản thẻ tín dụng trong 3 đến 5 ngày làm việc.",
        "Đơn hàng đã bàn giao cho đơn vị vận chuyển không thể tự hủy trên giao diện.",
        "Khách hàng cần liên hệ trực tiếp với nhà bán hàng bên thứ ba qua tin nhắn.",
        "Gói hàng bị hư hỏng rách nát sẽ được công ty vận chuyển bồi thường 100%.",
    ]

    fastembed_latencies_ms = []
    for _ in range(2):
        for text in sample_texts:
            t0 = time.monotonic()
            _ = await emb_service.get_embedding(text)
            fastembed_latencies_ms.append((time.monotonic() - t0) * 1000)

    avg_embed_ms = statistics.mean(fastembed_latencies_ms)
    p95_embed_ms = statistics.quantiles(fastembed_latencies_ms, n=20)[18]

    # 2. Benchmark Supabase DB Read Latency (10 order reads)
    db_read_latencies_ms = []
    for _ in range(5):
        t0 = time.monotonic()
        _ = (await session.execute(select(Order).limit(10))).scalars().all()
        db_read_latencies_ms.append((time.monotonic() - t0) * 1000)

    avg_db_read_ms = statistics.mean(db_read_latencies_ms)
    _p95_db_read_ms = (
        statistics.quantiles(db_read_latencies_ms, n=20)[18]
        if len(db_read_latencies_ms) >= 20
        else max(db_read_latencies_ms)
    )

    # 3. Benchmark Supabase pgvector Cosine Distance Query Latency
    test_vec = await emb_service.get_embedding(
        "Thời hạn đổi trả tiêu chuẩn là bao nhiêu ngày?"
    )
    pgvector_latencies_ms = []
    for _ in range(5):
        t0 = time.monotonic()
        _ = (
            await session.execute(
                select(
                    PolicyClause.clause_pk,
                    PolicyClause.embedding.cosine_distance(test_vec).label("distance"),
                )
                .order_by("distance")
                .limit(5)
            )
        ).all()
        pgvector_latencies_ms.append((time.monotonic() - t0) * 1000)

    avg_vector_query_ms = statistics.mean(pgvector_latencies_ms)

    metrics = [
        BenchmarkMetric(
            name="In-Process FastEmbed Latency (Mean)",
            target="<= 40.0",
            actual=f"{avg_embed_ms:.1f}",
            unit="ms",
            passed=avg_embed_ms <= 40.0,
            description="Thời gian trung bình sinh vector ngữ nghĩa 768 chiều trên CPU",
        ),
        BenchmarkMetric(
            name="In-Process FastEmbed Latency (p95)",
            target="<= 60.0",
            actual=f"{p95_embed_ms:.1f}",
            unit="ms",
            passed=p95_embed_ms <= 60.0,
            description="Phân vị 95 độ trễ sinh vector ngữ nghĩa",
        ),
        BenchmarkMetric(
            name="Supabase DB Order Read Latency",
            target="<= 200.0",
            actual=f"{avg_db_read_ms:.1f}",
            unit="ms",
            passed=avg_db_read_ms <= 200.0,
            description="Thời gian trung bình truy vấn dữ liệu đơn hàng qua kết nối mạng Supabase Pooler",
        ),
        BenchmarkMetric(
            name="Supabase pgvector Cosine Search Latency",
            target="<= 150.0",
            actual=f"{avg_vector_query_ms:.1f}",
            unit="ms",
            passed=avg_vector_query_ms <= 150.0,
            description="Thời gian thực thi phép toán khoảng cách cosine giữa vector truy vấn và 126 điều khoản",
        ),
    ]

    score = (
        min(100.0, (40.0 / max(avg_embed_ms, 1.0)) * 100) * 0.35
        + min(100.0, (60.0 / max(p95_embed_ms, 1.0)) * 100) * 0.25
        + min(100.0, (200.0 / max(avg_db_read_ms, 1.0)) * 100) * 0.20
        + min(100.0, (150.0 / max(avg_vector_query_ms, 1.0)) * 100) * 0.20
    )
    all_passed = all(m.passed for m in metrics)

    return PillarResult(
        pillar_name="Latency & Resource Performance",
        score=round(score, 1),
        passed=all_passed,
        metrics=metrics,
        details=[
            {"metric": "fastembed_mean_ms", "value": round(avg_embed_ms, 2)},
            {"metric": "fastembed_p95_ms", "value": round(p95_embed_ms, 2)},
            {"metric": "db_read_mean_ms", "value": round(avg_db_read_ms, 2)},
            {
                "metric": "pgvector_query_mean_ms",
                "value": round(avg_vector_query_ms, 2),
            },
        ],
    )
