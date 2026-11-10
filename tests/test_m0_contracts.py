"""Kiểm tra dữ liệu và đặc tả M0, không gọi API hoặc mô hình."""

import csv
import json
import sqlite3
from datetime import datetime
from pathlib import Path

from order_care.core.time_context import SAO_PAULO_TZ
from order_care.rules.amazon import AmazonPolicyEngine

ROOT = Path(__file__).resolve().parents[1]


def load(path):
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


def test_amazon_policy_cancel_evaluation():
    result = AmazonPolicyEngine().evaluate_action_eligibility(
        {
            "order_status": "processing",
            "customer_id": "c1",
            "paid_total_centavos": 8500,
            "items_count": 1,
            "payments_count": 1,
            "money_matched": True,
        },
        "cancel",
        datetime(2026, 11, 4, tzinfo=SAO_PAULO_TZ),
        requester_customer_id="c1",
    )
    assert result.status == "eligible"
    assert result.policy_clause_id == "AMZ-ORD-CANCEL-PRE"


def test_policies_cover_scenario_business_time():
    clauses = load("data/policies/policy_corpus.json")["clauses"]
    cases = load("data/demo/scenarios.json")["scenarios"]
    cases += load("data/eval/acceptance_cases.json")["cases"]
    cases += load("data/eval/dev_cases.json")["cases"]
    for case in cases:
        when = datetime.fromisoformat(case["business_time"])
        assert all(
            datetime.fromisoformat(c["effective_from"].replace("Z", "+00:00"))
            <= when
            <= datetime.fromisoformat(c["effective_to"].replace("Z", "+00:00"))
            for c in clauses
        ), case


def test_import_has_no_orphan_product_references():
    path = ROOT / "data/processed/base_dataset.db"
    if not path.exists():
        import pytest

        pytest.skip("Bản nhập Olist không có trong môi trường fixtures")
    with sqlite3.connect(path.as_uri() + "?mode=ro", uri=True) as conn:
        count = conn.execute(
            "SELECT COUNT(*) FROM order_items i LEFT JOIN products p "
            "ON p.product_id = i.product_id WHERE p.product_id IS NULL"
        ).fetchone()[0]
        assert count == 0


def test_demo_accounts_and_scenarios_resolve_fixture_orders():
    with (ROOT / "data/fixtures/orders.csv").open(encoding="utf-8", newline="") as f:
        orders = {r["order_id"]: r for r in csv.DictReader(f)}
    accounts = load("data/demo/accounts.json")["accounts"]
    customer_ids = {r["customer_id"] for r in orders.values()}
    assert all(
        a["customer_id_mapping"] in customer_ids
        for a in accounts
        if a["role"] == "customer"
    )
    for scenario in load("data/demo/scenarios.json")["scenarios"]:
        assert scenario["base_order_id"] in orders
        assert "order_override" in scenario
        assert scenario["initial_order"]["customer_id"] in customer_ids


def test_evaluation_cases_have_concrete_inputs_and_outcomes():
    for split in ("dev", "acceptance"):
        cases = load(f"data/eval/{split}_cases.json")["cases"]
        for case in cases:
            assert case["template_group_id"]
            assert case["scenario_group_id"]
            assert isinstance(case["initial_state"]["orders"], list)
            assert (
                case["initial_state"]["orders"]
                or case.get("expected_http_status") == 404
            )
            assert case["user_turns"]
            assert "order_status" in case["expected_final_state"]
            assert "refund_total_centavos" in case["expected_final_state"]
            assert "audit_actions" in case["expected_final_state"]
        if split == "acceptance":
            assert any(c["expected_final_state"]["execution_occurred"] for c in cases)
            assert any(c["approver_actions"] for c in cases)
            assert any(len(c["user_turns"]) > 1 for c in cases)
