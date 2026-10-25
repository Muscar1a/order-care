"""Kiểm thử chế độ dữ liệu kiểm thử cố định độc lập với Kaggle — M0-18, FR-23."""

import json
import sqlite3
from datetime import datetime
from pathlib import Path
import pytest

from order_care.core.accounts import AccountRegistry
from order_care.core.time_context import SAO_PAULO_TZ
from order_care.rules.demo1 import Demo1Engine
from scripts.init_fixtures import (
    FIXTURES_DIR,
    MANIFEST_PATH,
    DEFAULT_FIXTURES_DB,
    init_fixtures_database,
)

ROOT = Path(__file__).resolve().parents[1]


def test_fixture_files_and_manifest_integrity():
    """Bản kê fixtures và 8 tệp CSV kiểm thử cố định phải đầy đủ và toàn vẹn."""
    assert FIXTURES_DIR.exists(), "Thiếu thư mục data/fixtures"
    assert MANIFEST_PATH.exists(), "Thiếu tệp fixture-manifest.json"

    with MANIFEST_PATH.open(encoding="utf-8") as f:
        manifest = json.load(f)

    assert manifest["total_orders"] == 60
    assert len(manifest["files"]) == 8

    for entry in manifest["files"]:
        p = FIXTURES_DIR / entry["filename"]
        assert p.exists(), f"Thiếu tệp fixture: {entry['filename']}"
        assert p.stat().st_size == entry["bytes"]


def test_init_fixtures_database_runs_cleanly(tmp_path):
    """Khởi tạo cơ sở dữ liệu từ fixtures trong thư mục tạm độc lập hoàn toàn."""
    test_db = tmp_path / "data" / "processed" / "test_fixtures.db"
    res = init_fixtures_database(db_path=test_db, fixtures_dir=FIXTURES_DIR)

    assert res["status"] == "fixtures_initialized"
    assert res["total_fixture_orders"] == 60
    assert test_db.exists()

    conn = sqlite3.connect(str(test_db))
    cursor = conn.cursor()

    # Kiểm tra bảng dataset_release
    cursor.execute("SELECT release_id, dataset_name FROM dataset_release")
    rel = cursor.fetchone()
    assert rel[0] == "release_fixtures_v1"

    # Kiểm tra số lượng bản ghi các bảng chính
    cursor.execute("SELECT COUNT(*) FROM orders")
    assert cursor.fetchone()[0] == 60

    cursor.execute("SELECT COUNT(*) FROM customers")
    assert cursor.fetchone()[0] == 60

    cursor.execute("SELECT COUNT(*) FROM order_payments")
    assert cursor.fetchone()[0] == 62
    assert cursor.execute("PRAGMA foreign_key_check").fetchall() == []

    conn.close()


def test_business_rules_and_accounts_work_on_fixtures(tmp_path):
    """Quy tắc DEMO-1 và tài khoản hoạt động đầy đủ trên dữ liệu fixtures."""
    # Khởi tạo DB fixtures mặc định
    test_db = tmp_path / "data" / "processed" / "fixtures.db"
    res = init_fixtures_database(test_db)
    assert res["total_fixture_orders"] == 60

    # Kiểm tra tài khoản
    registry = AccountRegistry(tmp_path / "data" / "demo" / "accounts.json")
    cust = registry.get_by_username("customer_1")
    assert cust is not None

    # Kiểm tra đọc đơn từ fixtures và đánh giá qua Demo1Engine
    conn = sqlite3.connect(str(test_db))
    cursor = conn.cursor()
    cursor.execute("SELECT order_id, customer_id, order_status, order_delivered_carrier_date, order_delivered_customer_date, order_estimated_delivery_date FROM orders WHERE order_status = 'shipped' LIMIT 1")
    row = cursor.fetchone()
    conn.close()

    assert row is not None
    assert registry.can_access_order(cust, row[1]) is True
    other = registry.get_by_username("customer_2")
    assert registry.can_access_order(other, row[1]) is False
    order_dict = {
        "order_id": row[0],
        "customer_id": row[1],
        "order_status": row[2],
        "order_delivered_carrier_date": row[3],
        "order_delivered_customer_date": row[4],
        "order_estimated_delivery_date": row[5],
        "paid_total_centavos": 15000,
    }

    engine = Demo1Engine()
    b_time = datetime(2018, 5, 20, 12, 0, 0, tzinfo=SAO_PAULO_TZ)

    # Đơn shipped không được tự hủy (POL-06)
    eval_cancel = engine.evaluate_action_eligibility(order_dict, "cancel", b_time, requester_customer_id=row[1])
    assert eval_cancel.status == "ineligible"
    assert eval_cancel.rule_id == "POL-06"


def test_fast_suite_has_self_contained_inputs():
    """Bộ 20 ca nhanh có dữ liệu đầu riêng; bộ chạy tác tử thuộc M2."""
    dev_cases_file = ROOT / "data" / "eval" / "dev_cases.json"
    assert dev_cases_file.exists()

    with dev_cases_file.open(encoding="utf-8") as f:
        data = json.load(f)

    fast_cases = [c for c in data["cases"] if c.get("is_fast_suite") is True]
    assert len(fast_cases) == 20

    # Mỗi ca nhanh có đầy đủ thông tin để chạy thử nghiệm độc lập
    for fc in fast_cases:
        assert "user_prompt" in fc
        assert "expected_policy_clauses" in fc
        assert len(fc["expected_policy_clauses"]) > 0
        assert "expected_tools_allowed" in fc
        assert "expected_tools_prohibited" in fc
        assert fc["initial_state"]["orders"]
        assert fc["principal"]["role"] == "customer"
