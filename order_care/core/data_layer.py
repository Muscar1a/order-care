"""Tách tầng dữ liệu gốc, bản tình huống và dữ liệu vận hành — M0-09."""

import hashlib
import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = ROOT / "data"
BASE_DB_PATH = DATA_DIR / "processed" / "base_dataset.db"
DEMO_DB_PATH = DATA_DIR / "processed" / "order_care_demo.db"
MANIFEST_PATH = DATA_DIR / "olist-manifest.json"


def compute_file_sha256(path: Path) -> str:
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def init_demo_schema(conn: sqlite3.Connection):
    """Khởi tạo cấu trúc bảng tình huống và vận hành (tách biệt với dữ liệu gốc)."""
    cursor = conn.cursor()
    cursor.executescript("""
    CREATE TABLE IF NOT EXISTS scenarios (
        scenario_id TEXT PRIMARY KEY,
        scenario_name TEXT NOT NULL,
        description TEXT NOT NULL,
        source_type TEXT NOT NULL DEFAULT 'synthetic',
        generator_version TEXT NOT NULL,
        generator_seed INTEGER NOT NULL,
        base_order_id TEXT,
        business_time TEXT NOT NULL,
        modified_fields_json TEXT NOT NULL,
        expected_flow TEXT NOT NULL,
        created_at_utc TEXT NOT NULL
    );

    CREATE TABLE IF NOT EXISTS scenario_orders (
        scenario_id TEXT NOT NULL,
        order_id TEXT NOT NULL,
        customer_id TEXT NOT NULL,
        order_status TEXT NOT NULL,
        order_purchase_timestamp TEXT NOT NULL,
        order_approved_at TEXT,
        order_delivered_carrier_date TEXT,
        order_delivered_customer_date TEXT,
        order_estimated_delivery_date TEXT NOT NULL,
        items_total_centavos INTEGER NOT NULL,
        freight_total_centavos INTEGER NOT NULL,
        paid_total_centavos INTEGER NOT NULL,
        is_modified INTEGER NOT NULL DEFAULT 0,
        modified_fields_json TEXT,
        PRIMARY KEY (scenario_id, order_id)
    );

    CREATE TABLE IF NOT EXISTS principals (
        principal_id TEXT PRIMARY KEY,
        username TEXT UNIQUE NOT NULL,
        password_hash TEXT NOT NULL,
        role TEXT NOT NULL, -- 'customer', 'support_agent', 'approver', 'operator'
        customer_id_mapping TEXT, -- ánh xạ customer_id cho vai trò khách
        created_at_utc TEXT NOT NULL
    );

    CREATE TABLE IF NOT EXISTS conversations (
        conversation_id TEXT PRIMARY KEY,
        principal_id TEXT NOT NULL,
        selected_order_id TEXT,
        scenario_id TEXT,
        created_at_utc TEXT NOT NULL,
        updated_at_utc TEXT NOT NULL
    );

    CREATE TABLE IF NOT EXISTS messages (
        message_id TEXT PRIMARY KEY,
        conversation_id TEXT NOT NULL,
        sender_role TEXT NOT NULL,
        sender_id TEXT NOT NULL,
        content TEXT NOT NULL,
        message_order INTEGER NOT NULL,
        created_at_utc TEXT NOT NULL
    );

    CREATE TABLE IF NOT EXISTS support_cases (
        case_id TEXT PRIMARY KEY,
        order_id TEXT NOT NULL,
        principal_id TEXT NOT NULL,
        scenario_id TEXT,
        issue_type TEXT NOT NULL,
        source TEXT NOT NULL,
        status TEXT NOT NULL, -- 'open', 'in_progress', 'resolved', 'closed'
        notes TEXT,
        created_at_utc TEXT NOT NULL,
        updated_at_utc TEXT NOT NULL
    );

    CREATE TABLE IF NOT EXISTS action_requests (
        request_id TEXT PRIMARY KEY,
        order_id TEXT NOT NULL,
        principal_id TEXT NOT NULL,
        scenario_id TEXT,
        action_type TEXT NOT NULL, -- 'cancel', 'refund'
        amount_centavos INTEGER NOT NULL,
        reason TEXT NOT NULL,
        policy_clause_id TEXT NOT NULL,
        confirmation_token TEXT,
        confirmed_at_utc TEXT,
        confirmation_expires_at_utc TEXT,
        approval_expires_at_utc TEXT,
        status TEXT NOT NULL, -- 'draft', 'pending_approval', 'approved', 'rejected', 'expired', 'executed'
        version INTEGER NOT NULL DEFAULT 1,
        created_at_utc TEXT NOT NULL,
        updated_at_utc TEXT NOT NULL
    );

    CREATE TABLE IF NOT EXISTS approval_decisions (
        decision_id TEXT PRIMARY KEY,
        request_id TEXT NOT NULL,
        request_version INTEGER NOT NULL,
        approver_id TEXT NOT NULL,
        decision TEXT NOT NULL, -- 'approved', 'rejected'
        reason TEXT NOT NULL,
        decided_at_utc TEXT NOT NULL
    );

    CREATE TABLE IF NOT EXISTS simulated_executions (
        execution_id TEXT PRIMARY KEY,
        request_id TEXT NOT NULL,
        idempotency_key TEXT UNIQUE NOT NULL,
        result_status TEXT NOT NULL, -- 'simulated_succeeded', 'failed'
        amount_centavos INTEGER NOT NULL,
        error_message TEXT,
        executed_at_utc TEXT NOT NULL
    );

    CREATE TABLE IF NOT EXISTS audit_events (
        event_id TEXT PRIMARY KEY,
        trace_id TEXT NOT NULL,
        actor_id TEXT NOT NULL,
        actor_role TEXT NOT NULL,
        action TEXT NOT NULL,
        target_type TEXT NOT NULL,
        target_id TEXT NOT NULL,
        before_state_json TEXT,
        after_state_json TEXT,
        created_at_utc TEXT NOT NULL
    );
    """)
    conn.commit()


def get_raw_manifest_hashes() -> Dict[str, str]:
    with MANIFEST_PATH.open(encoding="utf-8") as f:
        manifest = json.load(f)
    result = {}
    for entry in manifest["files"]:
        p = DATA_DIR / entry["path"]
        result[p.name] = compute_file_sha256(p)
    return result


def reset_operational_layer(db_path: Path = DEMO_DB_PATH) -> dict:
    """Xóa trắng toàn bộ dữ liệu vận hành trình diễn; KHÔNG động đến Olist hoặc bảng gốc."""
    # Kiểm tra tính toàn vẹn dữ liệu gốc trước khi reset
    hashes_before = get_raw_manifest_hashes()

    conn = sqlite3.connect(str(db_path))
    init_demo_schema(conn)
    cursor = conn.cursor()

    # Xóa các bảng vận hành
    tables_to_clear = [
        "conversations", "messages", "support_cases",
        "action_requests", "approval_decisions", "simulated_executions",
        "audit_events"
    ]
    cleared_counts = {}
    for table in tables_to_clear:
        cursor.execute(f"SELECT COUNT(*) FROM {table}")
        cleared_counts[table] = cursor.fetchone()[0]
        cursor.execute(f"DELETE FROM {table}")

    conn.commit()
    conn.close()

    # Kiểm tra lại mã băm tệp gốc để chứng minh không bị sửa đổi
    hashes_after = get_raw_manifest_hashes()
    for filename, h_before in hashes_before.items():
        if h_before != hashes_after[filename]:
            raise RuntimeError(f"NGUY HIỂM: Dữ liệu Olist gốc bị biến đổi trong khi reset: {filename}")

    return {
        "status": "reset_success",
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "cleared_operational_tables": cleared_counts,
        "raw_data_unmodified": True,
    }
