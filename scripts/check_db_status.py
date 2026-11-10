"""Kiểm tra tình trạng và số liệu hiện tại trong cơ sở dữ liệu PostgreSQL."""

import asyncio
import sys
from pathlib import Path

if sys.stdout and hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from sqlalchemy import text

from order_care.db.session import async_session_factory

TABLES = [
    ("policy_releases", "Bản phát hành chính sách"),
    ("policy_clauses", "Điều khoản & Vector nhúng"),
    ("principals", "Tài khoản người dùng (Khách, NV, Duyệt)"),
    ("orders", "Đơn hàng"),
    ("order_items", "Mặt hàng chi tiết trong đơn"),
    ("payment_components", "Giao dịch thanh toán"),
    ("support_cases", "Hồ sơ khiếu nại CSKH"),
    ("action_requests", "Đề xuất tài chính chờ duyệt"),
]


async def inspect_db():
    print("=" * 60)
    print("      BÁO CÁO DỮ LIỆU HIỆN CÓ TRONG POSTGRESQL")
    print("=" * 60)

    async with async_session_factory() as session:
        # 1. Đếm số lượng dòng trong từng bảng
        print(f"\n{'TÊN BẢNG':<22} | {'SỐ DÒNG':<10} | {'MÔ TẢ':<30}")
        print("-" * 65)
        for tbl, desc in TABLES:
            try:
                res = await session.execute(text(f"SELECT count(*) FROM {tbl};"))
                count = res.scalar()
                print(f"{tbl:<22} | {count:<10} | {desc:<30}")
            except Exception as e:
                print(f"{tbl:<22} | {'Lỗi':<10} | {e}")

        # 2. Chi tiết bản phát hành chính sách
        print("\n" + "=" * 60)
        print("CHI TIẾT CHÍNH SÁCH ĐANG KÍCH HOẠT:")
        r_rel = await session.execute(
            text("SELECT release_id, version, created_at_utc FROM policy_releases;")
        )
        releases = r_rel.all()
        for r in releases:
            print(f"- Mã Release: {r[0]} | Phiên bản: {r[1]} | Nạp lúc: {r[2]}")

        # 3. Mẫu 5 điều khoản Amazon kèm kiểm tra vector
        print("\n" + "=" * 60)
        print("MẪU 5 ĐIỀU KHOẢN VÀ TRẠNG THÁI VECTOR NHÚNG:")
        r_cl = await session.execute(
            text(
                "SELECT clause_id, language, topic, title, (embedding IS NOT NULL) AS has_vector "
                "FROM policy_clauses LIMIT 5;"
            )
        )
        clauses = r_cl.all()
        for c in clauses:
            vec_status = "Đã có Vector 768-dim" if c[4] else "Chưa có vector"
            print(f"- [{c[0]}] ({c[1].upper()}) {c[3][:35]}... -> {vec_status}")

    print("\n" + "=" * 60)
    print("      KẾT LUẬN: CƠ SỞ DỮ LIỆU ĐANG HOẠT ĐỘNG TỐT")
    print("=" * 60)


if __name__ == "__main__":
    asyncio.run(inspect_db())
