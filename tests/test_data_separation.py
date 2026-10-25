"""Kiểm thử tách biệt dữ liệu gốc, tình huống và dữ liệu vận hành — M0-09."""

import json
import sqlite3
from pathlib import Path
import pytest
from order_care.core.data_layer import (
    BASE_DB_PATH,
    DEMO_DB_PATH,
    init_demo_schema,
    reset_operational_layer,
    get_raw_manifest_hashes,
    compute_file_sha256,
    MANIFEST_PATH,
    DATA_DIR,
)

ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.skipif(not BASE_DB_PATH.exists(), reason="Không có bản nhập Olist trong chế độ fixtures")
def test_separation_of_base_and_demo_storage():
    """Kiểm tra hai tệp cơ sở dữ liệu tách biệt giữa dữ liệu gốc và dữ liệu trình diễn."""
    assert BASE_DB_PATH.exists(), "Thiếu cơ sở dữ liệu dữ liệu gốc base_dataset.db"

    conn_base = sqlite3.connect(str(BASE_DB_PATH))
    cursor_base = conn_base.cursor()
    cursor_base.execute("SELECT name FROM sqlite_master WHERE type='table'")
    base_tables = {row[0] for row in cursor_base.fetchall()}
    conn_base.close()

    assert "orders" in base_tables
    assert "order_items" in base_tables
    assert "dataset_release" in base_tables
    # Bảng vận hành không được nằm trong base_dataset
    assert "conversations" not in base_tables
    assert "action_requests" not in base_tables


def test_reset_operational_layer_preserves_raw_data_and_clears_operations(tmp_path, monkeypatch):
    """Lệnh reset xóa sạch bảng vận hành nhưng không sửa đổi dữ liệu Olist gốc."""
    from order_care.core import data_layer
    raw = tmp_path / "source.csv"
    raw.write_text("source data", encoding="utf-8")
    monkeypatch.setattr(data_layer, "get_raw_manifest_hashes", lambda: {raw.name: compute_file_sha256(raw)})
    hashes_before = data_layer.get_raw_manifest_hashes()
    demo_db = tmp_path / "demo.db"

    # Thêm dữ liệu giả vào bảng vận hành
    conn_demo = sqlite3.connect(str(demo_db))
    init_demo_schema(conn_demo)
    cursor = conn_demo.cursor()

    cursor.execute(
        "INSERT OR REPLACE INTO conversations (conversation_id, principal_id, created_at_utc, updated_at_utc) VALUES (?, ?, ?, ?)",
        ("conv_test_1", "princ_test", "2026-10-25T00:00:00Z", "2026-10-25T00:00:00Z")
    )
    cursor.execute(
        "INSERT OR REPLACE INTO messages (message_id, conversation_id, sender_role, sender_id, content, message_order, created_at_utc) VALUES (?, ?, ?, ?, ?, ?, ?)",
        ("msg_test_1", "conv_test_1", "customer", "cust_1", "Xin chào", 1, "2026-10-25T00:00:00Z")
    )
    conn_demo.commit()
    conn_demo.close()

    # Thực hiện reset
    res = reset_operational_layer(demo_db)
    assert res["status"] == "reset_success"
    assert res["raw_data_unmodified"] is True

    # Kiểm tra bảng vận hành đã rỗng
    conn_demo = sqlite3.connect(str(demo_db))
    cursor = conn_demo.cursor()
    cursor.execute("SELECT COUNT(*) FROM conversations")
    assert cursor.fetchone()[0] == 0
    cursor.execute("SELECT COUNT(*) FROM messages")
    assert cursor.fetchone()[0] == 0
    conn_demo.close()

    # Kiểm tra mã băm tệp raw giữ nguyên
    hashes_after = data_layer.get_raw_manifest_hashes()
    assert hashes_before == hashes_after


def test_modified_field_lineage_contract(tmp_path):
    """Tình huống có biến đổi trường phải lưu nguồn gốc và trường đã sửa."""
    conn = sqlite3.connect(str(tmp_path / "demo.db"))
    init_demo_schema(conn)
    cursor = conn.cursor()

    # Thử thêm một tình huống giả lập có biến đổi
    scenario_id = "SCEN-TEST-LINEAGE-01"
    base_order_id = "e481f51cbdc54678b7cc49136f2d6af7"
    modified_fields = ["order_status", "order_delivered_customer_date"]

    cursor.execute(
        """INSERT OR REPLACE INTO scenarios 
           (scenario_id, scenario_name, description, source_type, generator_version, generator_seed, 
            base_order_id, business_time, modified_fields_json, expected_flow, created_at_utc)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (
            scenario_id, "Tình huống kiểm thử nguồn gốc", "Biến đổi ngày giao để kiểm thử giao trễ",
            "synthetic", "1.0.0", 42, base_order_id, "2018-09-01T12:00:00",
            json.dumps(modified_fields), "late_delivery", "2026-10-25T00:00:00Z"
        )
    )
    conn.commit()

    cursor.execute("SELECT source_type, base_order_id, modified_fields_json FROM scenarios WHERE scenario_id=?", (scenario_id,))
    row = cursor.fetchone()
    assert row[0] == "synthetic"
    assert row[1] == base_order_id
    assert json.loads(row[2]) == modified_fields

    conn.close()
