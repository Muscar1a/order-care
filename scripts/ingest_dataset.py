"""Lệnh nhập dữ liệu Olist có kiểm tra và cách ly lỗi — M0-08, FR-21.

Nguyên tắc:
1. Dữ liệu gốc chỉ đọc; kiểm tra SHA-256 trước và sau khi nhập.
2. Mọi ID và mã vùng giữ nguyên kiểu chuỗi (TEXT), bảo toàn số 0 đầu.
3. Số dòng đầu vào = số dòng chấp nhận + số dòng cách ly.
4. Mọi dòng cách ly đều có mã lỗi (error_code), nguồn và dữ liệu gốc.
5. Tiền tệ lưu bằng số nguyên centavo (BRL 1.00 = 100 centavo).
"""

import csv
import hashlib
import json
import sqlite3
import sys
from collections import Counter
from datetime import datetime
from decimal import Decimal, localcontext
from pathlib import Path

if sys.stdout and hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "data"
RAW_DIR = DATA_DIR / "raw" / "olist"
MANIFEST_PATH = DATA_DIR / "olist-manifest.json"
PROCESSED_DIR = DATA_DIR / "processed"
QUARANTINE_DIR = DATA_DIR / "quarantine"
REPORT_PATH = DATA_DIR / "reports" / "ingest-summary.json"
DB_PATH = PROCESSED_DIR / "base_dataset.db"


def compute_file_sha256(path: Path) -> str:
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def to_centavos(value: str) -> int:
    text = value.strip()
    if not text:
        return 0
    with localcontext() as ctx:
        ctx.prec = 28
        return int(Decimal(text) * 100)


def init_database(conn: sqlite3.Connection):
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

    CREATE TABLE IF NOT EXISTS quarantined_records (
        quarantine_id INTEGER PRIMARY KEY AUTOINCREMENT,
        table_name TEXT NOT NULL,
        source_file TEXT NOT NULL,
        line_number INTEGER NOT NULL,
        record_key TEXT NOT NULL,
        error_code TEXT NOT NULL,
        error_message TEXT NOT NULL,
        raw_record_json TEXT NOT NULL
    );
    """)
    conn.commit()


def run_ingest(manifest_path: Path = MANIFEST_PATH, db_path: Path = DB_PATH) -> dict:
    with manifest_path.open(encoding="utf-8") as f:
        manifest = json.load(f)

    manifest_hash = compute_file_sha256(manifest_path)
    entries = {Path(entry["path"]).name: entry for entry in manifest["files"]}

    # BƯỚC 1: Ghi nhận băm gốc của tất cả tệp raw để kiểm tra tính bất biến
    initial_hashes = {}
    for filename, entry in entries.items():
        file_path = DATA_DIR / entry["path"]
        initial_hashes[filename] = compute_file_sha256(file_path)
        if initial_hashes[filename] != entry["sha256"]:
            raise ValueError(f"Tệp gốc không khớp bản kê: {filename}")

    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    QUARANTINE_DIR.mkdir(parents=True, exist_ok=True)

    if db_path.exists():
        db_path.unlink()

    conn = sqlite3.connect(str(db_path))
    init_database(conn)
    cursor = conn.cursor()

    stats = {}
    quarantined_rows_list = []

    # 1. Categories
    cat_entry = entries["product_category_name_translation.csv"]
    cat_file = DATA_DIR / cat_entry["path"]
    cat_in = 0
    cat_acc = 0
    cat_known = set()
    with cat_file.open(encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        for line_no, row in enumerate(reader, start=2):
            cat_in += 1
            cat_name = row["product_category_name"].strip()
            cat_en = row["product_category_name_english"].strip()
            if not cat_name:
                quarantined_rows_list.append((
                    "categories", cat_entry["path"], line_no, f"line_{line_no}",
                    "ERR_EMPTY_PRIMARY_KEY", "Tên danh mục rỗng", json.dumps(row, ensure_ascii=False)
                ))
            else:
                cursor.execute(
                    "INSERT INTO categories (product_category_name, product_category_name_english) VALUES (?, ?)",
                    (cat_name, cat_en)
                )
                cat_known.add(cat_name)
                cat_acc += 1
    stats["categories"] = {"input": cat_in, "accepted": cat_acc, "quarantined": cat_in - cat_acc}

    # 2. Customers
    cust_entry = entries["olist_customers_dataset.csv"]
    cust_file = DATA_DIR / cust_entry["path"]
    cust_in = 0
    cust_acc = 0
    with cust_file.open(encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        for line_no, row in enumerate(reader, start=2):
            cust_in += 1
            cid = row["customer_id"].strip()
            if not cid:
                quarantined_rows_list.append((
                    "customers", cust_entry["path"], line_no, f"line_{line_no}",
                    "ERR_EMPTY_PRIMARY_KEY", "Mã khách hàng rỗng", json.dumps(row, ensure_ascii=False)
                ))
            else:
                cursor.execute(
                    "INSERT INTO customers VALUES (?, ?, ?, ?, ?)",
                    (cid, row["customer_unique_id"].strip(), row["customer_zip_code_prefix"].strip(),
                     row["customer_city"].strip(), row["customer_state"].strip())
                )
                cat_acc_cid = True
                cust_acc += 1
    stats["customers"] = {"input": cust_in, "accepted": cust_acc, "quarantined": cust_in - cust_acc}

    # 3. Sellers
    sell_entry = entries["olist_sellers_dataset.csv"]
    sell_file = DATA_DIR / sell_entry["path"]
    sell_in = 0
    sell_acc = 0
    with sell_file.open(encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        for line_no, row in enumerate(reader, start=2):
            sell_in += 1
            sid = row["seller_id"].strip()
            if not sid:
                quarantined_rows_list.append((
                    "sellers", sell_entry["path"], line_no, f"line_{line_no}",
                    "ERR_EMPTY_PRIMARY_KEY", "Mã người bán rỗng", json.dumps(row, ensure_ascii=False)
                ))
            else:
                cursor.execute(
                    "INSERT INTO sellers VALUES (?, ?, ?, ?)",
                    (sid, row["seller_zip_code_prefix"].strip(), row["seller_city"].strip(), row["seller_state"].strip())
                )
                sell_acc += 1
    stats["sellers"] = {"input": sell_in, "accepted": sell_acc, "quarantined": sell_in - sell_acc}

    # 4. Products (Có cách ly sản phẩm thiếu hoặc không có danh mục hợp lệ)
    prod_entry = entries["olist_products_dataset.csv"]
    prod_file = DATA_DIR / prod_entry["path"]
    prod_in = 0
    prod_acc = 0
    with prod_file.open(encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        for line_no, row in enumerate(reader, start=2):
            prod_in += 1
            pid = row["product_id"].strip()
            cat = row["product_category_name"].strip()
            if not pid:
                quarantined_rows_list.append((
                    "products", prod_entry["path"], line_no, f"line_{line_no}",
                    "ERR_EMPTY_PRIMARY_KEY", "Mã sản phẩm rỗng", json.dumps(row, ensure_ascii=False)
                ))
            elif not cat:
                quarantined_rows_list.append((
                    "products", prod_entry["path"], line_no, pid,
                    "ERR_NULL_CATEGORY", "Tên danh mục sản phẩm rỗng (610 bản ghi)", json.dumps(row, ensure_ascii=False)
                ))
            elif cat not in cat_known:
                quarantined_rows_list.append((
                    "products", prod_entry["path"], line_no, pid,
                    "ERR_UNKNOWN_CATEGORY", f"Danh mục '{cat}' không có trong từ điển dịch (13 bản ghi)", json.dumps(row, ensure_ascii=False)
                ))
            else:
                cursor.execute(
                    "INSERT INTO products VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    (
                        pid, cat,
                        int(row["product_name_lenght"]) if row["product_name_lenght"].strip() else None,
                        int(row["product_description_lenght"]) if row["product_description_lenght"].strip() else None,
                        int(row["product_photos_qty"]) if row["product_photos_qty"].strip() else None,
                        int(row["product_weight_g"]) if row["product_weight_g"].strip() else None,
                        int(row["product_length_cm"]) if row["product_length_cm"].strip() else None,
                        int(row["product_height_cm"]) if row["product_height_cm"].strip() else None,
                        int(row["product_width_cm"]) if row["product_width_cm"].strip() else None,
                    )
                )
                prod_acc += 1
    stats["products"] = {"input": prod_in, "accepted": prod_acc, "quarantined": prod_in - prod_acc}

    # 5. Orders
    ord_entry = entries["olist_orders_dataset.csv"]
    ord_file = DATA_DIR / ord_entry["path"]
    ord_in = 0
    ord_acc = 0
    with ord_file.open(encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        for line_no, row in enumerate(reader, start=2):
            ord_in += 1
            oid = row["order_id"].strip()
            cid = row["customer_id"].strip()
            if not oid:
                quarantined_rows_list.append((
                    "orders", ord_entry["path"], line_no, f"line_{line_no}",
                    "ERR_EMPTY_PRIMARY_KEY", "Mã đơn hàng rỗng", json.dumps(row, ensure_ascii=False)
                ))
            elif not cid:
                quarantined_rows_list.append((
                    "orders", ord_entry["path"], line_no, oid,
                    "ERR_EMPTY_FOREIGN_KEY", "Mã khách hàng của đơn rỗng", json.dumps(row, ensure_ascii=False)
                ))
            else:
                cursor.execute(
                    "INSERT INTO orders VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                    (
                        oid, cid, row["order_status"].strip(),
                        row["order_purchase_timestamp"].strip(),
                        row["order_approved_at"].strip() or None,
                        row["order_delivered_carrier_date"].strip() or None,
                        row["order_delivered_customer_date"].strip() or None,
                        row["order_estimated_delivery_date"].strip(),
                    )
                )
                ord_acc += 1
    stats["orders"] = {"input": ord_in, "accepted": ord_acc, "quarantined": ord_in - ord_acc}

    # 6. Order items
    items_entry = entries["olist_order_items_dataset.csv"]
    items_file = DATA_DIR / items_entry["path"]
    items_in = 0
    items_acc = 0
    with items_file.open(encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        for line_no, row in enumerate(reader, start=2):
            items_in += 1
            oid = row["order_id"].strip()
            item_id = row["order_item_id"].strip()
            if not oid or not item_id:
                quarantined_rows_list.append((
                    "order_items", items_entry["path"], line_no, f"line_{line_no}",
                    "ERR_EMPTY_PRIMARY_KEY", "Mã đơn hoặc mã dòng hàng rỗng", json.dumps(row, ensure_ascii=False)
                ))
            else:
                cursor.execute(
                    "INSERT INTO order_items VALUES (?, ?, ?, ?, ?, ?, ?)",
                    (
                        oid, int(item_id), row["product_id"].strip(), row["seller_id"].strip(),
                        row["shipping_limit_date"].strip(),
                        to_centavos(row["price"]),
                        to_centavos(row["freight_value"])
                    )
                )
                items_acc += 1
    stats["order_items"] = {"input": items_in, "accepted": items_acc, "quarantined": items_in - items_acc}

    # 7. Order payments
    pay_entry = entries["olist_order_payments_dataset.csv"]
    pay_file = DATA_DIR / pay_entry["path"]
    pay_in = 0
    pay_acc = 0
    with pay_file.open(encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        for line_no, row in enumerate(reader, start=2):
            pay_in += 1
            oid = row["order_id"].strip()
            seq = row["payment_sequential"].strip()
            if not oid or not seq:
                quarantined_rows_list.append((
                    "order_payments", pay_entry["path"], line_no, f"line_{line_no}",
                    "ERR_EMPTY_PRIMARY_KEY", "Mã đơn hoặc số thứ tự thanh toán rỗng", json.dumps(row, ensure_ascii=False)
                ))
            else:
                cursor.execute(
                    "INSERT INTO order_payments VALUES (?, ?, ?, ?, ?)",
                    (
                        oid, int(seq), row["payment_type"].strip(),
                        int(row["payment_installments"]),
                        to_centavos(row["payment_value"])
                    )
                )
                pay_acc += 1
    stats["order_payments"] = {"input": pay_in, "accepted": pay_acc, "quarantined": pay_in - pay_acc}

    # 8. Order reviews
    rev_entry = entries["olist_order_reviews_dataset.csv"]
    rev_file = DATA_DIR / rev_entry["path"]
    rev_in = 0
    rev_acc = 0
    with rev_file.open(encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        for line_no, row in enumerate(reader, start=2):
            rev_in += 1
            rid = row["review_id"].strip()
            oid = row["order_id"].strip()
            if not rid or not oid:
                quarantined_rows_list.append((
                    "order_reviews", rev_entry["path"], line_no, f"line_{line_no}",
                    "ERR_EMPTY_PRIMARY_KEY", "Mã đánh giá hoặc mã đơn rỗng", json.dumps(row, ensure_ascii=False)
                ))
            else:
                cursor.execute(
                    "INSERT INTO order_reviews VALUES (?, ?, ?, ?, ?, ?, ?)",
                    (
                        rid, oid, int(row["review_score"]),
                        row["review_comment_title"].strip() or None,
                        row["review_comment_message"].strip() or None,
                        row["review_creation_date"].strip(),
                        row["review_answer_timestamp"].strip()
                    )
                )
                rev_acc += 1
    stats["order_reviews"] = {"input": rev_in, "accepted": rev_acc, "quarantined": rev_in - rev_acc}

    # Lưu bản ghi cách ly vào cơ sở dữ liệu và CSV
    cursor.executemany(
        """INSERT INTO quarantined_records 
           (table_name, source_file, line_number, record_key, error_code, error_message, raw_record_json)
           VALUES (?, ?, ?, ?, ?, ?, ?)""",
        quarantined_rows_list
    )

    quarantine_csv_path = QUARANTINE_DIR / "quarantined_records.csv"
    with quarantine_csv_path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["quarantine_id", "table_name", "source_file", "line_number", "record_key", "error_code", "error_message", "raw_record_json"])
        for idx, item in enumerate(quarantined_rows_list, start=1):
            writer.writerow([idx, *item])

    summary = {
        "dataset": manifest["dataset"],
        "ingested_at": datetime.now().isoformat(),
        "db_path": str(DB_PATH),
        "quarantine_csv_path": str(quarantine_csv_path),
        "tables": stats,
        "total_input_rows": sum(s["input"] for s in stats.values()),
        "total_accepted_rows": sum(s["accepted"] for s in stats.values()),
        "total_quarantined_rows": sum(s["quarantined"] for s in stats.values()),
        "quarantine_codes_count": {},
    }

    code_counter = Counter(item[4] for item in quarantined_rows_list)
    summary["quarantine_codes_count"] = dict(code_counter)

    # Ghi dataset_release vào DB
    cursor.execute(
        """INSERT INTO dataset_release VALUES (?, ?, ?, ?, ?, ?, ?)""",
        (
            "release_olist_v1",
            manifest["dataset"],
            str(manifest["metadata_reported_current_version"]),
            manifest["license"],
            summary["ingested_at"],
            manifest_hash,
            json.dumps(summary, ensure_ascii=False)
        )
    )

    conn.commit()
    conn.close()

    # BƯỚC 2: Kiểm tra lại SHA-256 của toàn bộ tệp nguồn để xác nhận không bị sửa đổi
    for filename, entry in entries.items():
        file_path = DATA_DIR / entry["path"]
        current_hash = compute_file_sha256(file_path)
        if current_hash != initial_hashes[filename]:
            raise RuntimeError(f"NGUY HIỂM: Tệp nguồn đã bị thay đổi trong quá trình nhập: {filename}")

    REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
    with REPORT_PATH.open("w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2, ensure_ascii=False)

    return summary


def main():
    print("Bắt đầu nhập dữ liệu Olist có kiểm tra và cách ly lỗi (FR-21)...")
    summary = run_ingest()
    print("Hoàn thành nhập dữ liệu thành công:")
    print(f"- Tổng dòng đầu vào: {summary['total_input_rows']}")
    print(f"- Tổng dòng chấp nhận: {summary['total_accepted_rows']}")
    print(f"- Tổng dòng cách ly: {summary['total_quarantined_rows']}")
    print(f"- Phân bố mã cách ly: {summary['quarantine_codes_count']}")
    print(f"- Báo cáo: {REPORT_PATH}")


if __name__ == "__main__":
    main()
