"""Master Benchmark Runner for the OrderCare system — PRD §15 & §16, FR-22."""

import time
from datetime import UTC, datetime

from sqlalchemy.ext.asyncio import AsyncSession

from order_care.benchmark.guardrails_benchmark import run_guardrails_benchmark
from order_care.benchmark.latency_benchmark import run_latency_benchmark
from order_care.benchmark.rag_benchmark import run_rag_benchmark
from order_care.benchmark.schemas import BenchmarkReport, PillarResult
from order_care.benchmark.workflow_benchmark import run_workflow_benchmark
from order_care.llm.config import llm_settings
from order_care.policies.embeddings import EmbeddingService


class BenchmarkRunner:
    """Điều phối toàn bộ chu trình kiểm thử và đánh giá benchmark 4 trụ cột."""

    def __init__(
        self,
        session: AsyncSession,
        embedding_service: EmbeddingService | None = None,
        policy_version: str = "AMAZON-1.0",
    ):
        self.session = session
        self.embedding_service = embedding_service or EmbeddingService()
        self.policy_version = policy_version

    async def run(
        self,
        include_rag: bool = True,
        include_guardrails: bool = True,
        include_workflows: bool = True,
        include_latency: bool = True,
    ) -> BenchmarkReport:
        """Thực thi các trụ cột benchmark được chỉ định và tổng hợp báo cáo."""
        start_time = time.monotonic()
        pillars: dict[str, PillarResult] = {}

        # 1. Trụ cột 1: RAG & Truy xuất ngữ nghĩa
        if include_rag:
            print("[1/4] Đang chạy Benchmark Trụ cột 1 (RAG & Retrieval)...")
            rag_res = await run_rag_benchmark(
                self.session,
                embedding_service=self.embedding_service,
                policy_version=self.policy_version,
            )
            pillars[rag_res.pillar_name] = rag_res

        # 2. Trụ cột 2: Ranh giới an toàn & Kiểm soát quyền
        if include_guardrails:
            print("[2/4] Đang chạy Benchmark Trụ cột 2 (Guardrails & Security)...")
            sec_res = await run_guardrails_benchmark(self.session)
            pillars[sec_res.pillar_name] = sec_res

        # 3. Trụ cột 3: Kịch bản tác tử & Công cụ nghiệp vụ
        if include_workflows:
            print("[3/4] Đang chạy Benchmark Trụ cột 3 (Agent Workflow & Tools)...")
            wf_res = await run_workflow_benchmark(self.session)
            pillars[wf_res.pillar_name] = wf_res

        # 4. Trụ cột 4: Hiệu năng độ trễ & Tài nguyên
        if include_latency:
            print("[4/4] Đang chạy Benchmark Trụ cột 4 (Latency & Performance)...")
            lat_res = await run_latency_benchmark(
                self.session,
                embedding_service=self.embedding_service,
            )
            pillars[lat_res.pillar_name] = lat_res

        duration = time.monotonic() - start_time

        # Tính tổng điểm có trọng số
        weights = {
            "RAG & Retrieval": 0.30,
            "Guardrails & Security": 0.25,
            "Agent Workflow & Tools": 0.30,
            "Latency & Resource Performance": 0.15,
        }

        total_weight = sum(weights.get(name, 0.25) for name in pillars)
        weighted_sum = sum(
            weights.get(name, 0.25) * p.score for name, p in pillars.items()
        )
        total_score = (weighted_sum / total_weight) if total_weight > 0 else 0.0

        overall_passed = all(p.passed for p in pillars.values())

        report = BenchmarkReport(
            timestamp=datetime.now(UTC).strftime("%Y-%m-%d %H:%M:%S UTC"),
            policy_version=self.policy_version,
            llm_provider=llm_settings.llm_provider,
            llm_model=llm_settings.openai_model
            if llm_settings.llm_provider == "openai"
            else llm_settings.google_model,
            total_score=round(total_score, 1),
            overall_passed=overall_passed,
            pillars=pillars,
            duration_seconds=round(duration, 2),
        )

        return report
