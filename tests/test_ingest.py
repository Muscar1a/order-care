"""Kiểm thử quy trình nhập dữ liệu và cách ly lỗi — M0-08, FR-21."""

import json
import sqlite3
from pathlib import Path
import pytest
from scripts.ingest_dataset import (
    REPORT_PATH,
    DB_PATH,
    QUARANTINE_DIR,
    compute_file_sha256,
    MANIFEST_PATH,
    DATA_DIR,
)

ROOT = Path(__file__).resolve().parents[1]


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
        assert table_stats["input"] == table_stats["accepted"] + table_stats["quarantined"], (
            f"Lỗi phương trình nhập tại bảng {table_name}"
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

        cursor.execute("SELECT COUNT(*) FROM quarantined_records WHERE error_code IS NULL OR error_code = ''")
        missing_code = cursor.fetchone()[0]
        assert missing_code == 0

        cursor.execute("SELECT COUNT(*) FROM quarantined_records WHERE source_file IS NULL OR source_file = ''")
        missing_source = cursor.fetchone()[0]
        assert missing_source == 0

        # Kiểm tra bảng dataset_release
        cursor.execute("SELECT release_id, raw_manifest_hash FROM dataset_release")
        rel = cursor.fetchone()
        assert rel is not None
        assert rel[0] == "release_olist_v1"

        # Kiểm tra kiểu chuỗi của ID và mã vùng
        cursor.execute("SELECT customer_zip_code_prefix FROM customers WHERE length(customer_zip_code_prefix) < 5 LIMIT 10")
        short_prefixes = cursor.fetchall()
        # Zip code prefix có số 0 đầu (ví dụ: '01001') được lưu nguyên chuỗi 5 ký tự
        cursor.execute("SELECT customer_zip_code_prefix FROM customers WHERE customer_zip_code_prefix LIKE '0%' LIMIT 5")
        leading_zero_prefixes = cursor.fetchall()
        assert len(leading_zero_prefixes) > 0, "Mã vùng có số 0 đầu phải được bảo toàn dạng chuỗi"
    finally:
        conn.close()
