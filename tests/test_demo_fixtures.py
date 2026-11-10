"""Kiểm thử bộ tình huống trình diễn và hồ sơ duyệt mẫu — M0-14."""

import json
import sqlite3
from pathlib import Path

from scripts.generate_demo_fixtures import (
    APPROVALS_JSON_PATH,
    CATEGORIES,
    SCENARIOS_JSON_PATH,
    generate_fixtures,
)

ROOT = Path(__file__).resolve().parents[1]


def test_scenarios_count_and_coverage():
    """Tạo ít nhất 40 tình huống bao phủ 7 nhóm trạng thái."""
    assert SCENARIOS_JSON_PATH.exists(), "Thiếu tệp scenarios.json"
    with SCENARIOS_JSON_PATH.open(encoding="utf-8") as f:
        data = json.load(f)

    scenarios = data["scenarios"]
    assert len(scenarios) >= 40, f"Số tình huống {len(scenarios)} < 40"

    categories_found = {s["category"] for s in scenarios}
    for cat in CATEGORIES:
        assert cat in categories_found, f"Thiếu phân loại bắt buộc: {cat}"


def test_synthetic_metadata_lineage():
    """Tình huống giả lập phải có nhãn synthetic, seed, version, business_time và modified_fields."""
    with SCENARIOS_JSON_PATH.open(encoding="utf-8") as f:
        data = json.load(f)

    for sc in data["scenarios"]:
        assert sc["source_type"] == "synthetic"
        assert sc["generator_version"] == "1.1.0"
        assert sc["generator_seed"] == 20261025
        assert sc["business_time"] is not None and len(sc["business_time"]) > 0
        assert isinstance(sc["modified_fields"], list)
        assert sc["base_order_id"] is not None
        order = sc["initial_order"]
        assert len(sc["initial_items"]) == order["items_count"]
        assert len(sc["initial_payments"]) == order["payments_count"]
        total = (
            sum(p["payment_value_centavos"] for p in sc["initial_payments"])
            if sc["initial_payments"]
            else None
        )
        assert total == order["paid_total_centavos"]
        if sc["money_matched"]:
            assert (
                sum(
                    i["price_centavos"] + i["freight_value_centavos"]
                    for i in sc["initial_items"]
                )
                == total
            )


def test_sample_approvals_count_and_states():
    """Tạo ít nhất 12 hồ sơ duyệt mẫu bao phủ các trạng thái duyệt khác nhau."""
    assert APPROVALS_JSON_PATH.exists(), "Thiếu tệp sample_approvals.json"
    with APPROVALS_JSON_PATH.open(encoding="utf-8") as f:
        data = json.load(f)

    approvals = data["sample_approvals"]
    assert len(approvals) >= 12, f"Số hồ sơ duyệt {len(approvals)} < 12"

    statuses_found = {a["status"] for a in approvals}
    expected_statuses = {
        "pending_approval",
        "approved",
        "rejected",
        "expired",
        "needs_reconfirmation",
    }
    for st in expected_statuses:
        assert st in statuses_found, f"Thiếu trạng thái duyệt mẫu: {st}"
    assert any(a["execution_status"] == "simulated_succeeded" for a in approvals)


def test_demo_database_loaded_fixtures(tmp_path):
    """Dữ liệu tình huống được nạp thành công vào cơ sở dữ liệu order_care_demo.db."""
    from scripts.generate_demo_accounts import generate_accounts

    demo_dir = tmp_path / "demo"
    demo_db = tmp_path / "demo.db"
    generate_accounts(output_path=demo_dir / "accounts.json")
    generate_fixtures(demo_db, demo_dir)
    conn = sqlite3.connect(str(demo_db))
    cursor = conn.cursor()

    cursor.execute("SELECT COUNT(*) FROM scenarios")
    count_scenarios = cursor.fetchone()[0]
    assert count_scenarios >= 40

    cursor.execute("SELECT COUNT(*) FROM action_requests")
    count_requests = cursor.fetchone()[0]
    assert count_requests >= 12
    assert cursor.execute("SELECT COUNT(*) FROM scenario_orders").fetchone()[0] == 43
    assert (
        cursor.execute(
            "SELECT COUNT(*) FROM scenario_orders o LEFT JOIN principals p ON p.customer_id_mapping=o.customer_id WHERE p.principal_id IS NULL"
        ).fetchone()[0]
        == 0
    )

    conn.close()
