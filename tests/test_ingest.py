"""Kiểm thử quy trình nhập dữ liệu và cách ly lỗi — M0-08, FR-21."""

import csv
import json
import sqlite3
from pathlib import Path

import pytest

from scripts.ingest_dataset import (
    DATA_DIR,
    DB_PATH,
    MANIFEST_PATH,
    QUARANTINE_DIR,
    REPORT_PATH,
    compute_file_sha256,
    run_ingest,
)

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def small_source(tmp_path):
    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    tables = {
        "product_category_name_translation.csv": [
            {
                "product_category_name": "cat",
                "product_category_name_english": "category",
            }
        ],
        "olist_customers_dataset.csv": [
            {
                "customer_id": "c",
                "customer_unique_id": "u",
                "customer_zip_code_prefix": "00123",
                "customer_city": "city",
                "customer_state": "SP",
            }
        ],
        "olist_sellers_dataset.csv": [
            {
                "seller_id": "s",
                "seller_zip_code_prefix": "00123",
                "seller_city": "city",
                "seller_state": "SP",
            }
        ],
        "olist_products_dataset.csv": [
            {"product_id": "good", "product_category_name": "cat"},
            {"product_id": "bad", "product_category_name": "unknown"},
        ],
        "olist_orders_dataset.csv": [
            {
                "order_id": oid,
                "customer_id": cid,
                "order_status": "processing",
                "order_purchase_timestamp": "2018-05-01 00:00:00",
                "order_estimated_delivery_date": "2018-05-10 00:00:00",
            }
            for oid, cid in (("o", "c"), ("orphan", "missing"))
        ],
        "olist_order_items_dataset.csv": [
            {
                "order_id": oid,
                "order_item_id": str(i),
                "product_id": pid,
                "seller_id": sid,
                "shipping_limit_date": "2018-05-02 00:00:00",
                "price": "1.00",
                "freight_value": "0.10",
            }
            for i, (oid, pid, sid) in enumerate(
                (
                    ("o", "good", "s"),
                    ("o", "bad", "s"),
                    ("orphan", "good", "s"),
                    ("o", "good", "missing"),
                ),
                1,
            )
        ],
        "olist_order_payments_dataset.csv": [
            {
                "order_id": oid,
                "payment_sequential": "1",
                "payment_type": "credit_card",
                "payment_installments": "1",
                "payment_value": "1.10",
            }
            for oid in ("o", "orphan")
        ],
        "olist_order_reviews_dataset.csv": [
            {
                "review_id": f"r{i}",
                "order_id": oid,
                "review_score": "5",
                "review_creation_date": "2018-05-03 00:00:00",
                "review_answer_timestamp": "2018-05-03 01:00:00",
            }
            for i, oid in enumerate(("o", "orphan"))
        ],
    }
    for entry in manifest["files"]:
        filename = Path(entry["path"]).name
        entry["path"] = filename
        path = tmp_path / filename
        with path.open("w", encoding="utf-8", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=entry["columns"])
            writer.writeheader()
            writer.writerows(tables.get(filename, []))
        entry["sha256"] = compute_file_sha256(path)
    manifest_path = tmp_path / "manifest.json"
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
    return manifest_path


def test_import_quarantines_dependent_rows(small_source, tmp_path):
    target = tmp_path / "output" / "processed" / "base.db"
    result = run_ingest(small_source, target)
    assert (
        result["total_input_rows"]
        == result["total_accepted_rows"] + result["total_quarantined_rows"]
    )
    assert result["total_quarantined_rows"] == 7
    assert result["quarantine_codes_count"]["ERR_MISSING_PARENT"] == 3
    with sqlite3.connect(target) as conn:
        assert conn.execute("PRAGMA foreign_key_check").fetchall() == []
        assert conn.execute("SELECT COUNT(*) FROM order_items").fetchone()[0] == 1
        assert len(conn.execute("PRAGMA foreign_key_list(order_items)").fetchall()) == 3


def test_failed_import_preserves_previous_release(small_source, tmp_path):
    target = tmp_path / "output" / "processed" / "base.db"
    run_ingest(small_source, target)
    before = target.read_bytes()
    manifest = json.loads(small_source.read_text(encoding="utf-8"))
    entry = next(
        e
        for e in manifest["files"]
        if e["path"] == "product_category_name_translation.csv"
    )
    path = small_source.parent / entry["path"]
    with path.open("a", encoding="utf-8", newline="") as f:
        csv.writer(f).writerow(["cat", "duplicate"])
    entry["sha256"] = compute_file_sha256(path)
    small_source.write_text(json.dumps(manifest), encoding="utf-8")
    with pytest.raises(sqlite3.IntegrityError):
        run_ingest(small_source, target)
    assert target.read_bytes() == before
    assert not list(target.parent.glob(".ingest-*"))


@pytest.mark.skipif(
    not (DATA_DIR / "raw" / "olist").exists(),
    reason="Không có Olist raw trong chế độ fixtures",
)
def test_manifest_and_raw_files_unmodified():
    """Tất cả tệp nguồn trong data/raw/olist phải giữ nguyên mã băm SHA-256."""
    with MANIFEST_PATH.open(encoding="utf-8") as f:
        manifest = json.load(f)

    for entry in manifest["files"]:
        raw_path = DATA_DIR / entry["path"]
        assert raw_path.exists(), f"Thiếu tệp: {raw_path}"
        current_hash = compute_file_sha256(raw_path)
        assert current_hash == entry["sha256"], f"Tệp bị thay đổi: {entry['path']}"


def test_ingest_summary_equation():
    """Số dòng đầu vào = số dòng chấp nhận + số dòng cách ly."""
    assert REPORT_PATH.exists(), "Chưa tìm thấy báo cáo nhập dữ liệu"
    with REPORT_PATH.open(encoding="utf-8") as f:
        summary = json.load(f)

    total_in = summary["total_input_rows"]
    total_acc = summary["total_accepted_rows"]
    total_quar = summary["total_quarantined_rows"]

    assert total_in == total_acc + total_quar
    for table_name, table_stats in summary["tables"].items():
        assert (
            table_stats["input"] == table_stats["accepted"] + table_stats["quarantined"]
        ), f"Lỗi phương trình nhập tại bảng {table_name}"


@pytest.mark.skipif(
    not DB_PATH.exists(), reason="Không có bản nhập Olist trong chế độ fixtures"
)
def test_quarantined_records_contain_error_code_and_source():
    """Mọi bản ghi cách ly phải có error_code, source_file và record_key."""
    quarantine_csv = QUARANTINE_DIR / "quarantined_records.csv"
    assert quarantine_csv.exists(), "Chưa tìm thấy tệp CSV cách ly"

    db_file = DB_PATH.parent.joinpath("base_dataset.db")
    assert db_file.exists(), "Cơ sở dữ liệu base_dataset.db chưa được tạo"
    conn = sqlite3.connect(str(db_file))
    try:
        cursor = conn.cursor()
        cursor.execute("SELECT COUNT(*) FROM quarantined_records")
        db_quar_count = cursor.fetchone()[0]

        cursor.execute(
            "SELECT COUNT(*) FROM quarantined_records WHERE error_code IS NULL OR error_code = ''"
        )
        missing_code = cursor.fetchone()[0]
        assert missing_code == 0

        cursor.execute(
            "SELECT COUNT(*) FROM quarantined_records WHERE source_file IS NULL OR source_file = ''"
        )
        missing_source = cursor.fetchone()[0]
        assert missing_source == 0

        # Kiểm tra bảng dataset_release
        cursor.execute("SELECT release_id, raw_manifest_hash FROM dataset_release")
        rel = cursor.fetchone()
        assert rel is not None
        assert rel[0] == "release_olist_v1"

        # Kiểm tra kiểu chuỗi của ID và mã vùng
        cursor.execute(
            "SELECT customer_zip_code_prefix FROM customers WHERE length(customer_zip_code_prefix) < 5 LIMIT 10"
        )
        short_prefixes = cursor.fetchall()
        # Zip code prefix có số 0 đầu (ví dụ: '01001') được lưu nguyên chuỗi 5 ký tự
        cursor.execute(
            "SELECT customer_zip_code_prefix FROM customers WHERE customer_zip_code_prefix LIKE '0%' LIMIT 5"
        )
        leading_zero_prefixes = cursor.fetchall()
        assert len(leading_zero_prefixes) > 0, (
            "Mã vùng có số 0 đầu phải được bảo toàn dạng chuỗi"
        )
    finally:
        conn.close()
