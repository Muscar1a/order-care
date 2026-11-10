"""Trích xuất tập dữ liệu kiểm thử cố định (fixtures) đại diện — M0-18, FR-23.

Tạo tập dữ liệu mẫu nhỏ gọn (~60 đơn hàng) bao phủ mọi trạng thái và ranh giới nghiệp vụ:
- delivered (giao chuẩn, giao trễ)
- approved, processing, created (tiền kiểm hủy tự phục vụ)
- shipped (đang vận chuyển, chặn tự hủy)
- canceled (đủ điều kiện hoàn tiền)
- unavailable (cần xem xét)
- lệch tiền, thiếu dòng hàng, thiếu thanh toán
Thu thập toàn bộ bản ghi liên kết: items, payments, reviews, customers, products, sellers, categories.
"""

import csv
import hashlib
import json
import sqlite3
import sys
from pathlib import Path

if sys.stdout and hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "data"
BASE_DB = DATA_DIR / "processed" / "base_dataset.db"
FIXTURES_DIR = DATA_DIR / "fixtures"
MANIFEST_PATH = FIXTURES_DIR / "fixture-manifest.json"


def compute_file_sha256(path: Path) -> str:
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def export_fixtures():
    if not BASE_DB.exists():
        raise FileNotFoundError(f"Chưa tìm thấy cơ sở dữ liệu gốc: {BASE_DB}")

    FIXTURES_DIR.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(BASE_DB))
    cursor = conn.cursor()

    selected_order_ids = set()

    # 1. Chọn mẫu đơn theo từng trạng thái
    statuses = [
        "delivered",
        "shipped",
        "processing",
        "canceled",
        "invoiced",
        "unavailable",
        "approved",
        "created",
    ]
    for st in statuses:
        cursor.execute(
            "SELECT order_id FROM orders WHERE order_status = ? ORDER BY order_id LIMIT 8",
            (st,),
        )
        for row in cursor.fetchall():
            selected_order_ids.add(row[0])

    # 2. Đơn thiếu thanh toán (đơn duy nhất trong Olist)
    cursor.execute("""
        SELECT o.order_id FROM orders o
        LEFT JOIN order_payments p ON o.order_id = p.order_id
        WHERE p.order_id IS NULL ORDER BY o.order_id LIMIT 1
    """)
    row = cursor.fetchone()
    if row:
        selected_order_ids.add(row[0])

    # 3. Đơn thiếu dòng hàng
    cursor.execute("""
        SELECT o.order_id FROM orders o
        LEFT JOIN order_items i ON o.order_id = i.order_id
        WHERE i.order_id IS NULL ORDER BY o.order_id LIMIT 5
    """)
    for row in cursor.fetchall():
        selected_order_ids.add(row[0])

    order_ids_list = sorted(selected_order_ids)
    print(f"Tổng số đơn hàng được chọn làm fixtures: {len(order_ids_list)}")

    placeholders = ",".join("?" for _ in order_ids_list)

    # 4. Trích xuất orders
    cursor.execute(
        f"SELECT * FROM orders WHERE order_id IN ({placeholders}) ORDER BY order_id",
        order_ids_list,
    )
    orders_rows = cursor.fetchall()
    orders_cols = [desc[0] for desc in cursor.description]

    customer_ids = {row[1] for row in orders_rows}

    # 5. Trích xuất order_items
    cursor.execute(
        f"SELECT * FROM order_items WHERE order_id IN ({placeholders}) ORDER BY order_id, order_item_id",
        order_ids_list,
    )
    items_rows = cursor.fetchall()
    items_cols = [desc[0] for desc in cursor.description]

    product_ids = {row[2] for row in items_rows}
    seller_ids = {row[3] for row in items_rows}

    # 6. Trích xuất order_payments
    cursor.execute(
        f"SELECT * FROM order_payments WHERE order_id IN ({placeholders}) ORDER BY order_id, payment_sequential",
        order_ids_list,
    )
    payments_rows = cursor.fetchall()
    payments_cols = [desc[0] for desc in cursor.description]

    # 7. Trích xuất order_reviews
    cursor.execute(
        f"SELECT * FROM order_reviews WHERE order_id IN ({placeholders}) ORDER BY order_id, review_id",
        order_ids_list,
    )
    reviews_rows = cursor.fetchall()
    reviews_cols = [desc[0] for desc in cursor.description]

    # 8. Trích xuất customers
    cust_placeholders = ",".join("?" for _ in customer_ids)
    cursor.execute(
        f"SELECT * FROM customers WHERE customer_id IN ({cust_placeholders}) ORDER BY customer_id",
        sorted(customer_ids),
    )
    cust_rows = cursor.fetchall()
    cust_cols = [desc[0] for desc in cursor.description]

    # 9. Trích xuất sellers
    seller_placeholders = ",".join("?" for _ in seller_ids)
    cursor.execute(
        f"SELECT * FROM sellers WHERE seller_id IN ({seller_placeholders}) ORDER BY seller_id",
        sorted(seller_ids),
    )
    sellers_rows = cursor.fetchall()
    sellers_cols = [desc[0] for desc in cursor.description]

    # 10. Trích xuất products
    prod_placeholders = ",".join("?" for _ in product_ids)
    cursor.execute(
        f"SELECT * FROM products WHERE product_id IN ({prod_placeholders}) ORDER BY product_id",
        sorted(product_ids),
    )
    prods_rows = cursor.fetchall()
    prods_cols = [desc[0] for desc in cursor.description]

    category_names = {row[1] for row in prods_rows if row[1]}

    # 11. Trích xuất categories
    if category_names:
        cat_placeholders = ",".join("?" for _ in category_names)
        cursor.execute(
            f"SELECT * FROM categories WHERE product_category_name IN ({cat_placeholders}) ORDER BY product_category_name",
            sorted(category_names),
        )
        cats_rows = cursor.fetchall()
    else:
        cursor.execute("SELECT * FROM categories LIMIT 20")
        cats_rows = cursor.fetchall()
    cats_cols = [desc[0] for desc in cursor.description]

    conn.close()

    tables_data = [
        ("orders.csv", orders_cols, orders_rows),
        ("order_items.csv", items_cols, items_rows),
        ("order_payments.csv", payments_cols, payments_rows),
        ("order_reviews.csv", reviews_cols, reviews_rows),
        ("customers.csv", cust_cols, cust_rows),
        ("sellers.csv", sellers_cols, sellers_rows),
        ("products.csv", prods_cols, prods_rows),
        ("categories.csv", cats_cols, cats_rows),
    ]

    manifest_files = []
    for filename, cols, rows in tables_data:
        file_path = FIXTURES_DIR / filename
        with file_path.open("w", encoding="utf-8", newline="") as f:
            writer = csv.writer(f, lineterminator="\n")
            writer.writerow(cols)
            writer.writerows(rows)
        file_hash = compute_file_sha256(file_path)
        manifest_files.append(
            {
                "filename": filename,
                "rows": len(rows),
                "columns": cols,
                "sha256": file_hash,
                "bytes": file_path.stat().st_size,
            }
        )
        print(f"- Đã lưu {filename}: {len(rows)} bản ghi")

    manifest = {
        "dataset_name": "Order Care Seed Fixtures",
        "version": "1.0.0",
        "description": "Tập dữ liệu kiểm thử cố định độc lập với Kaggle phục vụ chạy môi trường sạch",
        "total_orders": len(orders_rows),
        "files": manifest_files,
    }

    with MANIFEST_PATH.open("w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2, ensure_ascii=False)

    print(f"Bản kê fixtures đã xuất: {MANIFEST_PATH}")
    return manifest


def main():
    print("Bắt đầu trích xuất tập dữ liệu kiểm thử cố định (M0-18)...")
    manifest = export_fixtures()
    print(
        f"Trích xuất thành công: {manifest['total_orders']} đơn hàng và 8 tệp dữ liệu cố định."
    )


if __name__ == "__main__":
    main()
