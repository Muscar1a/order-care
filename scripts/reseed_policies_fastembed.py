"""Script dọn dẹp và nạp lại toàn bộ vector chính sách vào Supabase bằng FastEmbed thật.

PRD §6.2 — Mô hình BAAI/bge-base-en-v1.5 (768 chiều, chuẩn hóa cosine).
"""

import asyncio
import os
import sys
from pathlib import Path

# Cấu hình event loop tương thích cho Windows
if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
load_dotenv(ROOT / ".env")

from sqlalchemy import delete, func, select, text
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine

from order_care.db.config import normalize_database_url
from order_care.db.models import PolicyClause, PolicyRelease
from order_care.policies.embeddings import EmbeddingService
from order_care.policies.schemas import PolicySearchQuery
from order_care.policies.service import load_corpus_into_db, search_policies


async def run_reseed():
    db_url = os.getenv("DATABASE_URL")
    if not db_url:
        print("[LỖI] Không tìm thấy biến DATABASE_URL trong .env")
        sys.exit(1)

    normalized_url = normalize_database_url(db_url)
    engine = create_async_engine(normalized_url, echo=False)

    print("==================================================================")
    print("BẮT ĐẦU TÁI NẠP CHÍNH SÁCH VỚI FASTEMBED BAAI/bge-base-en-v1.5")
    print("==================================================================")

    # 1. Khởi tạo EmbeddingService và kiểm tra mô hình thật
    print("\n[1/4] Khởi tạo mô hình FastEmbed in-process...")
    emb_service = EmbeddingService()
    if emb_service._local_model is None:
        print("[LỖI] FastEmbed model không thể khởi tạo!")
        sys.exit(1)
    print(f" -> Đã nạp FastEmbed mô hình: {emb_service.model} (chiều: {emb_service.dimension})")

    # 2. Xóa dữ liệu chính sách cũ
    print("\n[2/4] Dọn dẹp dữ liệu chính sách cũ trên Supabase...")
    async with engine.begin() as conn:
        res_del_clauses = await conn.execute(delete(PolicyClause))
        res_del_releases = await conn.execute(delete(PolicyRelease))
        print(f" -> Đã xóa {res_del_clauses.rowcount} bản ghi từ bảng policy_clauses.")
        print(f" -> Đã xóa {res_del_releases.rowcount} bản ghi từ bảng policy_releases.")

    # 3. Nạp lại toàn bộ chính sách với vector thật
    print("\n[3/4] Tính toán vector ngữ nghĩa thật và nạp vào Supabase...")
    corpus_path = ROOT / "data" / "policies" / "policy_corpus.json"
    async with AsyncSession(engine) as session:
        total_loaded = await load_corpus_into_db(
            session=session,
            corpus_path=corpus_path,
            embedding_service=emb_service,
        )
        await session.commit()
    print(f" -> Đã nạp thành công {total_loaded} điều khoản với vector FastEmbed thật.")

    # 4. Kiểm chứng chất lượng 3 lớp
    print("\n[4/4] Tiến hành kiểm chứng chất lượng 3 lớp:")
    async with AsyncSession(engine) as session:
        # Lớp 1: Kiểm tra số lượng
        count_clauses = await session.scalar(select(func.count(PolicyClause.clause_pk)))
        count_releases = await session.scalar(select(func.count(PolicyRelease.release_id)))
        print(f" -> Lớp 1 (Số lượng): {count_clauses} clauses, {count_releases} releases.")
        assert count_clauses > 0, "Không có điều khoản nào trong CSDL!"

        # Lớp 2: Kiểm tra bản chất vector
        sample = await session.get(PolicyClause, "AMAZON-1.0_AMZ-RET-STD-30D_vi")
        assert sample is not None, "Không tìm thấy điều khoản mẫu AMAZON-1.0_AMZ-RET-STD-30D_vi"
        vec = list(sample.embedding)
        norm = sum(x * x for x in vec) ** 0.5
        mock_seed_prefix = [-0.047162, -0.048798, -0.049947, -0.050597, -0.050741]
        is_still_mock = [round(x, 6) for x in vec[:5]] == mock_seed_prefix

        print(f" -> Lớp 2 (Bản chất vector):")
        print(f"    + 5 phần tử đầu: {[round(x, 4) for x in vec[:5]]}")
        print(f"    + L2-norm: {norm:.6f} (chuẩn hóa = 1.0)")
        print(f"    + Trùng khớp với Mock SHA-256 cũ? {is_still_mock} (Phải là False!)")
        assert not is_still_mock, "[THẤT BẠI] Vector trong CSDL vẫn là Mock cũ!"

        # Lớp 3: Thử nghiệm tìm kiếm ngữ nghĩa thực tế
        print("\n -> Lớp 3 (Truy vấn ngữ nghĩa thực tế qua search_policies):")
        test_queries = [
            ("Khách muốn đổi trả hàng sau 20 ngày nhận", "vi", "AMAZON-1.0"),
            ("Kiện hàng bị hư hỏng hoặc giao thiếu sản phẩm", "vi", "AMAZON-1.0"),
            ("Customer wants to return defective item", "en", "AMAZON-1.0"),
        ]

        for q_text, lang, ver in test_queries:
            query = PolicySearchQuery(query=q_text, language=lang, version=ver, limit=2)
            results = await search_policies(session, query, embedding_service=emb_service)
            print(f"    Query: '{q_text}' [{lang}]")
            for rank, r in enumerate(results, 1):
                print(f"      Top {rank}: [{r.clause_id}] {r.title} (Score tương đồng: {r.score:.4f})")

    print("\n==================================================================")
    print("HOÀN TẤT TÁI NẠP CHÍNH SÁCH! CƠ SỞ DỮ LIỆU ĐÃ SẴN SÀNG 100%.")
    print("==================================================================")


if __name__ == "__main__":
    asyncio.run(run_reseed())
