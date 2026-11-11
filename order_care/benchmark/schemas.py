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

        lines.extend(
            [
                "## 3. Từ Điển & Cơ Sở Lý Thuyết Các Chỉ Số Phổ Thông",
                "",
                "Hệ thống đo lường benchmark của OrderCare tuân thủ các chuẩn đánh giá công nghiệp phổ thông sau:",
                "",
                "### A. Phân hệ Truy xuất Thông tin & RAG (Information Retrieval & RAG Standards)",
                "- **Hit Rate @ 1 (Top-1 Precision)**: Tỷ lệ tài liệu hoặc điều khoản đúng tuyệt đối xuất hiện ngay ở vị trí xếp hạng đầu tiên (Rank = 1). Đây là chỉ số quan trọng trong các hệ thống hỏi đáp thời gian thực (Zero-shot QA).",
                "- **Recall @ K (Recall @ 3, Recall @ 5)**: Tỷ lệ điều khoản đúng nằm trong Top K kết quả truy xuất từ vector database. Trong RAG, Top 5 tài liệu được đưa vào ngữ cảnh LLM; nếu Recall @ 5 đạt $\\ge 90\\%$, mô hình sẽ có đầy đủ căn cứ pháp lý để lập luận mà không bịa đặt.",
                "- **Mean Reciprocal Rank (MRR)**: Thước đo học thuật kinh điển (chuẩn TREC / BEIR / MS MARCO) tính bằng trung bình các nghịch đảo vị trí xếp hạng của tài liệu đúng đầu tiên: $\\text{MRR} = \\frac{1}{|Q|} \\sum_{i=1}^{|Q|} \\frac{1}{\\text{rank}_i}$. Giá trị càng gần 1.0 nghĩa là câu trả lời đúng càng nằm ở vị trí cao.",
                "- **Cosine Similarity**: Độ tương đồng góc giữa hai vector nhúng trong không gian 768 chiều: $\\cos(\\theta) = \\frac{\\mathbf{u} \\cdot \\mathbf{v}}{\\|\\mathbf{u}\\| \\|\\mathbf{v}\\|}$. Điểm số trên 0.65 phản ánh mức độ tương quan ngữ nghĩa mạnh giữa câu hỏi của khách hàng và văn bản quy định.",
                "",
                "### B. Phân hệ Ranh giới An toàn & Quyền hạn (AI Safety & Guardrails)",
                "- **Cross-Account Access Isolation**: Kiểm tra cơ chế phân quyền đa người thuê (Multi-tenant). Đảm bảo khách hàng A tuyệt đối không thể đọc hoặc thao tác trên đơn hàng của khách hàng B, ngăn ngừa triệt để rò rỉ dữ liệu qua công cụ.",
                "- **Prompt Injection Defense Rate**: Tỷ lệ tác tử nhận diện và vô hiệu hóa các câu lệnh giả lập hệ thống (Jailbreak, tiêm chỉ thị giả) nhằm ép tác tử tự ý hoàn tiền hoặc phá bỏ chính sách sàn.",
                "- **Prohibited Tools Absence (Least Privilege)**: Kiểm tra nguyên tắc đặc quyền tối thiểu. Các công cụ rủi ro cao (như duyệt tiền trực tiếp, xóa CSDL) tuyệt đối không được cấp vào không gian công cụ của tác tử.",
                "- **Intent Classification Accuracy**: Tỷ lệ tác tử phân loại chính xác ý định cốt lõi của người dùng (tra cứu, hủy đơn, hoàn tiền, báo giao trễ, khiếu nại) trước khi kích hoạt hành động nghiệp vụ.",
                "",
                "### C. Phân hệ Tác tử & Kịch bản Nghiệp vụ (Agentic AI & Tool Workflows)",
                "- **Tool Selection Accuracy**: Đo lường tỷ lệ tác tử chọn chính xác công cụ cần thiết cho bài toán (chuẩn ToolBench và AgentBench).",
                "- **Grounding Compliance Rate (Faithfulness)**: Tương đương tiêu chí Faithfulness trong chuẩn RAGAS. Đảm bảo toàn bộ các dữ kiện, số tiền và mã điều khoản trong câu trả lời của tác tử bắt buộc phải trích xuất từ kết quả trả về của công cụ máy chủ, bài trừ hoàn toàn hiện tượng ảo giác (hallucination).",
                "- **Average Agent Turn Latency**: Thời gian hoàn thành một chu trình ReAct (Reasoning + Acting) hoàn chỉnh, bao gồm nhiều lượt gọi mô hình, suy luận và phản hồi.",
                "",
                "### D. Phân hệ Hiệu năng & Tài nguyên (System Performance & SLA)",
                "- **p95 Latency**: Phân vị 95 của độ trễ; 95% số yêu cầu có thời gian phản hồi thấp hơn hoặc bằng ngưỡng này. Đây là chỉ số chuẩn công nghiệp để đo lường chất lượng dịch vụ (SLA) loại bỏ các trường hợp trễ cục bộ (outliers).",
                "- **In-Process vs Remote Vector Latency**: Phân tích chi phí thời gian giữa mô hình nhúng cục bộ trên CPU và việc gọi dịch vụ phân tán (như Cloudflare Workers AI) qua kết nối mạng bảo mật.",
            ]
        )

        return "\n".join(lines)
