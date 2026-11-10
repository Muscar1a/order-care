"""Command-line interface to execute the OrderCare benchmark suite.

Usage:
    python scripts/run_benchmark.py --all
    python scripts/run_benchmark.py --rag-only
    python scripts/run_benchmark.py --guardrails-only
    python scripts/run_benchmark.py --workflow-only
    python scripts/run_benchmark.py --latency-only
    python scripts/run_benchmark.py --output reports/benchmark_report.md
"""

import argparse
import asyncio
import sys
from pathlib import Path

# Cấu hình event loop tương thích Windows
if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from dotenv import load_dotenv

load_dotenv(ROOT / ".env")

from order_care.benchmark.runner import BenchmarkRunner
from order_care.db import async_session_factory


async def main():
    parser = argparse.ArgumentParser(
        description="Chạy bộ benchmark đánh giá hệ thống OrderCare."
    )
    parser.add_argument(
        "--all",
        action="store_true",
        default=True,
        help="Chạy toàn bộ 4 trụ cột benchmark.",
    )
    parser.add_argument(
        "--rag-only",
        action="store_true",
        help="Chỉ chạy benchmark RAG & truy xuất chính sách.",
    )
    parser.add_argument(
        "--guardrails-only",
        action="store_true",
        help="Chỉ chạy benchmark ranh giới an toàn và kiểm soát quyền.",
    )
    parser.add_argument(
        "--workflow-only",
        action="store_true",
        help="Chỉ chạy benchmark kịch bản tác tử và công cụ.",
    )
    parser.add_argument(
        "--latency-only",
        action="store_true",
        help="Chỉ chạy benchmark hiệu năng độ trễ và tài nguyên.",
    )
    parser.add_argument(
        "--output",
        type=str,
        default="reports/benchmark_report.md",
        help="Đường dẫn tệp Markdown xuất báo cáo.",
    )
    parser.add_argument(
        "--policy-version",
        type=str,
        default="AMAZON-1.0",
        help="Phiên bản chính sách đánh giá.",
    )

    args = parser.parse_args()

    # Determine which pillars to run
    if args.rag_only:
        include_rag, include_guard, include_wf, include_lat = True, False, False, False
    elif args.guardrails_only:
        include_rag, include_guard, include_wf, include_lat = False, True, False, False
    elif args.workflow_only:
        include_rag, include_guard, include_wf, include_lat = False, False, True, False
    elif args.latency_only:
        include_rag, include_guard, include_wf, include_lat = False, False, False, True
    else:
        include_rag, include_guard, include_wf, include_lat = True, True, True, True

    print("==================================================================")
    print("      BẮT ĐẦU CHẠY BỘ BENCHMARK HỆ THỐNG ORDERCARE (PRD §15/§16)   ")
    print("==================================================================")
    print(f"- Phiên bản chính sách: {args.policy_version}")
    print(
        f"- Trụ cột đánh giá: RAG={include_rag}, Guardrails={include_guard}, Workflow={include_wf}, Latency={include_lat}\n"
    )

    async with async_session_factory() as session:
        runner = BenchmarkRunner(session=session, policy_version=args.policy_version)
        report = await runner.run(
            include_rag=include_rag,
            include_guardrails=include_guard,
            include_workflows=include_wf,
            include_latency=include_lat,
        )

    md_content = report.to_markdown()

    # Save to output file
    out_path = Path(args.output)
    if not out_path.is_absolute():
        out_path = ROOT / out_path
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(md_content, encoding="utf-8")

    print("\n" + "=" * 66)
    print(
        f"  KẾT QUẢ TỔNG QUAN: {report.total_score:.1f} / 100 — {'ĐẠT (PASSED)' if report.overall_passed else 'CHƯA ĐẠT (FAILED)'}"
    )
    print("=" * 66)
    for name, p in report.pillars.items():
        status = "PASSED" if p.passed else "FAILED"
        print(f"  * {name:<32}: {p.score:>5.1f}% [{status}]")
    print(f"\n-> Báo cáo Markdown chi tiết đã xuất tại: {out_path}")
    print("=" * 66)


if __name__ == "__main__":
    asyncio.run(main())
