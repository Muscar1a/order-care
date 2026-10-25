"""Khởi tạo môi trường từ dữ liệu kiểm thử cố định độc lập — M0-18, FR-23.

Đặc điểm:
- Không cần quyền tải Kaggle hoặc tệp nén 45 MB.
- Đọc trực tiếp từ data/fixtures/*.csv.
- Tạo và nạp đầy đủ cơ sở dữ liệu SQLite, chính sách, tài khoản và tình huống.
- Đạt tiêu chuẩn NFR-08: môi trường sạch chạy lại từ cấu hình và dữ liệu cố định.
"""

import csv
import hashlib
import json
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path

if sys.stdout and hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from order_care.core.accounts import DEFAULT_DEMO_PASSWORD, password_hasher
from order_care.core.data_layer import init_demo_schema
from scripts.build_policies import generate_corpus
from scripts.generate_demo_accounts import generate_accounts
from scripts.generate_demo_fixtures import generate_fixtures

DATA_DIR = ROOT / "data"
FIXTURES_DIR = DATA_DIR / "fixtures"
MANIFEST_PATH = FIXTURES_DIR / "fixture-manifest.json"
DEFAULT_FIXTURES_DB = DATA_DIR / "processed" / "fixtures_dataset.db"


def compute_file_sha256(path: Path) -> str:
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def init_fixtures_database(db_path: Path = DEFAULT_FIXTURES_DB, fixtures_dir: Path = FIXTURES_DIR) -> dict:
    """Nạp cơ sở dữ liệu hoàn toàn từ thư mục fixtures mà không cần data/raw/olist/."""
    manifest_file = fixtures_dir / "fixture-manifest.json"
    if not manifest_file.exists():
        raise FileNotFoundError(f"Không tìm thấy bản kê fixtures: {manifest_file}")

    with manifest_file.open(encoding="utf-8") as f:
        manifest = json.load(f)

    # 1. Kiểm tra toàn vẹn các tệp fixtures
    for entry in manifest["files"]:
        p = fixtures_dir / entry["filename"]
        if not p.exists():
            raise FileNotFoundError(f"Thiếu tệp fixture: {p}")
        if compute_file_sha256(p) != entry["sha256"]:
            raise ValueError(f"Tệp fixture bị thay đổi: {entry['filename']}")

    # 2. Khởi tạo cơ sở dữ liệu
    db_path.parent.mkdir(parents=True, exist_ok=True)
    if db_path.exists():
        db_path.unlink()

    conn = sqlite3.connect(str(db_path))
    cursor = conn.cursor()

    cursor.executescript("""
    PRAGMA foreign_keys = OFF;

    CREATE TABLE IF NOT EXISTS dataset_release (
        release_id TEXT PRIMARY KEY,
        dataset_name TEXT NOT NULL,
        version TEXT NOT NULL,
        license TEXT NOT NULL,
        ingested_at TEXT NOT NULL,
        raw_manifest_hash TEXT NOT NULL,
        summary_json TEXT NOT NULL
    );

    CREATE TABLE IF NOT EXISTS categories (
        product_category_name TEXT PRIMARY KEY,
        product_category_name_english TEXT NOT NULL
    );

    CREATE TABLE IF NOT EXISTS customers (
        customer_id TEXT PRIMARY KEY,
        customer_unique_id TEXT NOT NULL,
        customer_zip_code_prefix TEXT NOT NULL,
        customer_city TEXT NOT NULL,
        customer_state TEXT NOT NULL
    );

    CREATE TABLE IF NOT EXISTS sellers (
        seller_id TEXT PRIMARY KEY,
        seller_zip_code_prefix TEXT NOT NULL,
        seller_city TEXT NOT NULL,
        seller_state TEXT NOT NULL
    );

    CREATE TABLE IF NOT EXISTS products (
        product_id TEXT PRIMARY KEY,
        product_category_name TEXT,
        product_name_lenght INTEGER,
        product_description_lenght INTEGER,
        product_photos_qty INTEGER,
        product_weight_g INTEGER,
        product_length_cm INTEGER,
        product_height_cm INTEGER,
        product_width_cm INTEGER
    );

    CREATE TABLE IF NOT EXISTS orders (
        order_id TEXT PRIMARY KEY,
        customer_id TEXT NOT NULL,
        order_status TEXT NOT NULL,
        order_purchase_timestamp TEXT NOT NULL,
        order_approved_at TEXT,
        order_delivered_carrier_date TEXT,
        order_delivered_customer_date TEXT,
        order_estimated_delivery_date TEXT NOT NULL
    );

    CREATE TABLE IF NOT EXISTS order_items (
        order_id TEXT NOT NULL,
        order_item_id INTEGER NOT NULL,
        product_id TEXT NOT NULL,
        seller_id TEXT NOT NULL,
        shipping_limit_date TEXT NOT NULL,
        price_centavos INTEGER NOT NULL,
        freight_value_centavos INTEGER NOT NULL,
        PRIMARY KEY (order_id, order_item_id)
    );

    CREATE TABLE IF NOT EXISTS order_payments (
        order_id TEXT NOT NULL,
        payment_sequential INTEGER NOT NULL,
        payment_type TEXT NOT NULL,
        payment_installments INTEGER NOT NULL,
        payment_value_centavos INTEGER NOT NULL,
        PRIMARY KEY (order_id, payment_sequential)
    );

    CREATE TABLE IF NOT EXISTS order_reviews (
        review_id TEXT NOT NULL,
        order_id TEXT NOT NULL,
        review_score INTEGER NOT NULL,
        review_comment_title TEXT,
        review_comment_message TEXT,
        review_creation_date TEXT NOT NULL,
        review_answer_timestamp TEXT NOT NULL,
        PRIMARY KEY (review_id, order_id)
    );
    """)

    table_file_map = {
        "categories": "categories.csv",
        "customers": "customers.csv",
        "sellers": "sellers.csv",
        "products": "products.csv",
        "orders": "orders.csv",
        "order_items": "order_items.csv",
        "order_payments": "order_payments.csv",
        "order_reviews": "order_reviews.csv",
    }

    loaded_counts = {}
    for table, filename in table_file_map.items():
        file_path = fixtures_dir / filename
        with file_path.open(encoding="utf-8", newline="") as f:
            reader = csv.reader(f)
            headers = next(reader)
            rows = list(reader)

        placeholders = ",".join("?" for _ in headers)
        cursor.executemany(f"INSERT INTO {table} ({','.join(headers)}) VALUES ({placeholders})", rows)
        loaded_counts[table] = len(rows)

    # Ghi nhận phát hành bản fixtures
    now_utc = datetime.now(timezone.utc).isoformat()
    manifest_hash = compute_file_sha256(manifest_file)
    cursor.execute(
        "INSERT INTO dataset_release VALUES (?, ?, ?, ?, ?, ?, ?)",
        (
            "release_fixtures_v1",
            manifest["dataset_name"],
            manifest["version"],
            "CC BY-NC-SA 4.0",
            now_utc,
            manifest_hash,
            json.dumps({"loaded_tables": loaded_counts}, ensure_ascii=False)
        )
    )

    conn.commit()
    conn.close()

    # 3. Đảm bảo chính sách, tài khoản và tình huống được khởi tạo sẵn sàng
    policy_corpus = generate_corpus()
    accounts_payload = generate_accounts()
    fixtures_payload = generate_fixtures()

    return {
        "status": "fixtures_initialized",
        "db_path": str(db_path),
        "loaded_tables": loaded_counts,
        "total_fixture_orders": loaded_counts.get("orders", 0),
        "policy_clauses_count": policy_corpus["total_clauses"],
        "accounts_count": len(accounts_payload["accounts"]),
        "scenarios_count": fixtures_payload["scenarios_count"],
        "approvals_count": fixtures_payload["approvals_count"],
    }


def main():
    print("Bắt đầu khởi tạo hệ thống từ dữ liệu kiểm thử cố định (M0-18)...")
    res = init_fixtures_database()
    print("Khởi tạo thành công từ fixtures (hoàn toàn độc lập với Kaggle):")
    print(f"- Cơ sở dữ liệu: {res['db_path']}")
    print(f"- Số đơn hàng kiểm thử: {res['total_fixture_orders']}")
    print(f"- Bảng nạp: {res['loaded_tables']}")
    print(f"- Số điều khoản chính sách: {res['policy_clauses_count']}")
    print(f"- Số tài khoản: {res['accounts_count']}")
    print(f"- Số tình huống: {res['scenarios_count']}")


if __name__ == "__main__":
    main()
