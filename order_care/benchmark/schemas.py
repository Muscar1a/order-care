"""Schemas and data models for the OrderCare benchmark suite — PRD §15 & §16, FR-22."""

from dataclasses import dataclass, field
from typing import Any


@dataclass
class BenchmarkMetric:
    """A single measured benchmark metric."""

    name: str
    target: float | str
    actual: float | str
    unit: str
    passed: bool
    description: str


@dataclass
class PillarResult:
    """Aggregated results for one benchmark pillar."""

    pillar_name: str
    score: float  # 0.0 to 100.0
    passed: bool
    metrics: list[BenchmarkMetric]
    details: list[dict[str, Any]] = field(default_factory=list)


@dataclass
class BenchmarkReport:
    """Comprehensive benchmark execution report."""

    timestamp: str
    policy_version: str
    llm_provider: str
    llm_model: str
    total_score: float
    overall_passed: bool
    pillars: dict[str, PillarResult]
    duration_seconds: float

    def to_markdown(self) -> str:
        """Render report as GitHub Flavored Markdown."""
        lines = [
            "# Báo Cáo Benchmark Hệ Thống OrderCare",
            "",
            f"- **Thời điểm kiểm thử:** `{self.timestamp}`",
            f"- **Phiên bản chính sách:** `{self.policy_version}`",
            f"- **Mô hình ngôn ngữ:** `{self.llm_provider} / {self.llm_model}`",
            f"- **Tổng điểm chất lượng:** **{self.total_score:.1f} / 100**",
            f"- **Kết quả chung:** {'✅ **ĐẠT (PASSED)**' if self.overall_passed else '❌ **CHƯA ĐẠT (FAILED)**'}",
            f"- **Thời gian thực thi:** `{self.duration_seconds:.2f}s`",
            "",
            "## 1. Bảng Điểm Từng Trụ Cột",
            "",
            "| Trụ cột đánh giá | Trọng số | Điểm số | Trạng thái |",
            "| :--- | :--- | :--- | :--- |",
        ]

        weights = {
            "RAG & Retrieval": 30,
            "Guardrails & Security": 25,
            "Agent Workflow & Tools": 30,
            "Latency & Resource Performance": 15,
        }

        for name, pillar in self.pillars.items():
            w = weights.get(name, 25)
            status_badge = "✅ Đạt" if pillar.passed else "❌ Chưa đạt"
            lines.append(
                f"| {name} | {w}% | **{pillar.score:.1f}%** | {status_badge} |"
            )

        lines.extend(
            [
                "",
                "## 2. Chi Tiết Các Chỉ Số Đo Lường",
                "",
            ]
        )

        for name, pillar in self.pillars.items():
            lines.extend(
                [
                    f"### {name} (Điểm: {pillar.score:.1f}%)",
                    "",
                    "| Chỉ số | Mục tiêu | Kết quả thực tế | Trạng thái | Diễn giải |",
                    "| :--- | :--- | :--- | :--- | :--- |",
                ]
            )
            for m in pillar.metrics:
                m_status = "✅ Đạt" if m.passed else "❌ Không đạt"
                lines.append(
                    f"| {m.name} | `{m.target}` {m.unit} | `{m.actual}` {m.unit} | {m_status} | {m.description} |"
                )
            lines.append("")

        return "\n".join(lines)
