"""Nạp dữ liệu trình diễn vào cơ sở dữ liệu PostgreSQL — M3-01 & Demo Setup."""

import asyncio
import csv
import hashlib
import json
import logging
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

if sys.stdout and hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
if sys.stderr and hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8")

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from order_care.auth.service import password_hasher

from order_care.db.models import (
    ActionQuote,
    ActionRequest,
    ApprovalDecision,
    DatasetRelease,
    Order,
    OrderItem,
    PaymentComponent,
    Principal,
    Scenario,
    SimulatedExecution,
    SupportCase,
    utc_now,
)
from order_care.db.session import transaction_scope
from order_care.policies.service import load_corpus_into_db

DATA_DIR = ROOT / "data"
FIXTURES_DIR = DATA_DIR / "fixtures"
DEMO_DIR = DATA_DIR / "demo"


async def seed_dataset_release(session: AsyncSession) -> None:
    """Nạp bản ghi phát hành dữ liệu chuẩn release_fixtures_v1."""
    stmt = select(DatasetRelease).where(DatasetRelease.release_id == "release_fixtures_v1")
    existing = (await session.execute(stmt)).scalar_one_or_none()
    if existing is None:
        rel = DatasetRelease(
            release_id="release_fixtures_v1",
            dataset_name="Order Care Demo Fixtures",
            version="1.0",
            license="CC BY-NC-SA 4.0",
            created_at_utc=utc_now(),
            manifest_sha256="0" * 64,
            report_json=json.dumps({"description": "Demo dataset fixtures"}),
        )
        session.add(rel)
        await session.flush()
        logger.info("Đã nạp DatasetRelease 'release_fixtures_v1'.")


async def seed_principals(session: AsyncSession) -> int:
    """Nạp tài khoản demo từ data/demo/accounts.json và băm chuẩn transit digest cho Web Crypto."""
    accounts_file = DEMO_DIR / "accounts.json"
    if not accounts_file.exists():
        logger.warning("Không tìm thấy %s", accounts_file)
        return 0

    data = json.loads(accounts_file.read_text(encoding="utf-8"))
    count = 0
    now = utc_now()
    default_pwd = data.get("default_demo_password", "DemoPassword@2026!")
    transit_digest = hashlib.sha256(
        f"order_care_auth_v1:{default_pwd}".encode("utf-8")
    ).hexdigest()
    digest_hash = password_hasher.hash(transit_digest)

    for acc in data.get("accounts", []):
        stmt = select(Principal).where(Principal.principal_id == acc["principal_id"])
        existing = (await session.execute(stmt)).scalar_one_or_none()
        if existing is None:
            p = Principal(
                principal_id=acc["principal_id"],
                username=acc["username"],
                password_hash=digest_hash,
                role=acc["role"],
                full_name=acc.get("full_name", acc["username"]),
                customer_id_mapping=acc.get("customer_id_mapping"),
                created_at_utc=now,
            )
            session.add(p)
            count += 1
        else:
            existing.password_hash = digest_hash

    await session.flush()
    logger.info("Đã nạp %d tài khoản Principal.", count)
    return count


async def seed_scenarios(session: AsyncSession) -> int:
    """Nạp các kịch bản trình diễn từ data/demo/scenarios.json."""
    scenarios_file = DEMO_DIR / "scenarios.json"
    if not scenarios_file.exists():
        return 0

    data = json.loads(scenarios_file.read_text(encoding="utf-8"))
    count = 0
    now = utc_now()

    for sc in data.get("scenarios", []):
        stmt = select(Scenario).where(Scenario.scenario_id == sc["scenario_id"])
        existing = (await session.execute(stmt)).scalar_one_or_none()
        if existing is None:
            s = Scenario(
                scenario_id=sc["scenario_id"],
                scenario_name=sc.get("scenario_name", sc["scenario_id"]),
                description=sc.get("description", ""),
                source_type=sc.get("source_type", "synthetic"),
                dataset_release_id="release_fixtures_v1",
                generator_version=sc.get("generator_version", "1.1.0"),
                generator_seed=int(sc.get("generator_seed", 20261025)),
                base_order_id=sc.get("base_order_id"),
                business_time=str(sc.get("business_time", "")),
                modified_fields_json=json.dumps(sc.get("modified_fields", [])),
                expected_flow=sc.get("expected_flow", "cancellation"),
                created_at_utc=now,
            )
            session.add(s)
            count += 1

    await session.flush()
    logger.info("Đã nạp %d kịch bản Scenario.", count)
    return count


async def seed_orders(session: AsyncSession) -> tuple[int, int, int]:
    """Nạp đơn hàng, sản phẩm và thanh toán từ data/fixtures/."""
    orders_csv = FIXTURES_DIR / "orders.csv"
    items_csv = FIXTURES_DIR / "order_items.csv"
    payments_csv = FIXTURES_DIR / "order_payments.csv"

    if not orders_csv.exists():
        return 0, 0, 0

    order_count = 0
    item_count = 0
    payment_count = 0

    # 1. Orders
    with orders_csv.open("r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            oid = row["order_id"]
            stmt = select(Order).where(Order.order_id == oid)
            existing = (await session.execute(stmt)).scalar_one_or_none()
            if existing is None:
                o = Order(
                    order_id=oid,
                    customer_id=row["customer_id"],
                    order_status=row["order_status"],
                    order_purchase_timestamp=row["order_purchase_timestamp"],
                    order_approved_at=row.get("order_approved_at") or None,
                    order_delivered_carrier_date=row.get("order_delivered_carrier_date") or None,
                    order_delivered_customer_date=row.get("order_delivered_customer_date") or None,
                    order_estimated_delivery_date=row["order_estimated_delivery_date"],
                    source_type="raw",
                )
                session.add(o)
                order_count += 1
            else:
                if existing.source_type != "raw":
                    existing.source_type = "raw"

    await session.flush()

    # 2. Items
    if items_csv.exists():
        with items_csv.open("r", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for row in reader:
                item_id = int(row["order_item_id"])
                oid = row["order_id"]
                stmt = select(OrderItem).where(
                    OrderItem.order_id == oid,
                    OrderItem.order_item_id == item_id,
                )
                existing = (await session.execute(stmt)).scalar_one_or_none()
                price_centavos = (
                    int(row["price_centavos"])
                    if "price_centavos" in row and row["price_centavos"] != ""
                    else int(round(float(row.get("price", 0.0)) * 100))
                )
                freight_centavos = (
                    int(row["freight_value_centavos"])
                    if "freight_value_centavos" in row and row["freight_value_centavos"] != ""
                    else int(round(float(row.get("freight_value", 0.0)) * 100))
                )
                if existing is None:
                    it = OrderItem(
                        order_item_id=item_id,
                        order_id=oid,
                        product_id=row["product_id"],
                        seller_id=row["seller_id"],
                        price_centavos=price_centavos,
                        freight_value_centavos=freight_centavos,
                    )
                    session.add(it)
                    item_count += 1
                else:
                    existing.price_centavos = price_centavos
                    existing.freight_value_centavos = freight_centavos
        await session.flush()

    # 3. Payments
    if payments_csv.exists():
        with payments_csv.open("r", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for row in reader:
                seq = int(row["payment_sequential"])
                oid = row["order_id"]
                stmt = select(PaymentComponent).where(
                    PaymentComponent.order_id == oid,
                    PaymentComponent.payment_sequential == seq,
                )
                existing = (await session.execute(stmt)).scalar_one_or_none()
                val_centavos = (
                    int(row["payment_value_centavos"])
                    if "payment_value_centavos" in row and row["payment_value_centavos"] != ""
                    else int(round(float(row.get("payment_value", 0.0)) * 100))
                )
                if existing is None:
                    p = PaymentComponent(
                        order_id=oid,
                        payment_sequential=seq,
                        payment_type=row["payment_type"],
                        payment_installments=int(row.get("payment_installments", 1)),
                        payment_value_centavos=val_centavos,
                    )
                    session.add(p)
                    payment_count += 1
                else:
                    existing.payment_value_centavos = val_centavos
        await session.flush()

    logger.info("Đã nạp %d Orders, %d Items, %d Payments.", order_count, item_count, payment_count)
    return order_count, item_count, payment_count


async def seed_action_requests(session: AsyncSession) -> int:
    """Nạp các yêu cầu duyệt hoàn tiền mẫu từ data/demo/sample_approvals.json."""
    approvals_file = DEMO_DIR / "sample_approvals.json"
    if not approvals_file.exists():
        return 0

    data = json.loads(approvals_file.read_text(encoding="utf-8"))
    count = 0
    now = utc_now()

    for item in data.get("sample_approvals", []):
        req_id = f"req_{item['case_id'].lower().replace('-', '_')}"
        stmt = select(ActionRequest).where(ActionRequest.request_id == req_id)
        existing = (await session.execute(stmt)).scalar_one_or_none()
        if existing is None:
            order_stmt = select(Order).where(Order.order_id == item["order_id"])
            order_exists = (await session.execute(order_stmt)).scalar_one_or_none()
            if not order_exists:
                continue

            qid = f"quo_{item['case_id'].lower().replace('-', '_')}"
            quote = ActionQuote(
                quote_id=qid,
                order_id=item["order_id"],
                principal_id=item.get("principal_id", "princ_cust_01"),
                action_type=item["action_type"],
                amount_centavos=item["amount_centavos"],
                reason=item["reason"],
                policy_clause_id=item.get("policy_clause_id", "REF-01"),
                policy_version="DEMO-1.0",
                quote_hash="mock_hash_" + item["case_id"],
                confirmation_token="tok_" + item["case_id"].lower().replace("-", "_") + "_secret",
                expires_at_utc=now + timedelta(hours=24),
                status="confirmed",
                created_at_utc=now,
            )
            session.add(quote)
            await session.flush()

            status = item.get("status", "pending_approval")
            is_active = status == "pending_approval"
            ar = ActionRequest(
                request_id=req_id,
                order_id=item["order_id"],
                principal_id=item.get("principal_id", "princ_cust_01"),
                dataset_release_id="release_fixtures_v1",
                scenario_id=None,
                quote_id=qid,
                action_type=item["action_type"],
                amount_centavos=item["amount_centavos"],
                reason=item["reason"],
                policy_clause_id=item.get("policy_clause_id", "POL-04"),
                policy_version="DEMO-1.0",
                status=status,
                is_active=is_active,
                approval_expires_at_utc=now + timedelta(days=2),
                created_at_utc=now,
            )
            session.add(ar)
            await session.flush()

            if item.get("decision") and item.get("approver_id"):
                dec = ApprovalDecision(
                    decision_id=f"dec_{item['case_id'].lower().replace('-', '_')}",
                    request_id=req_id,
                    request_version=1,
                    approver_id=item["approver_id"],
                    decision=item["decision"],
                    reason=item.get("decision_reason", "Đã xét duyệt theo quy định"),
                    decided_at_utc=now,
                )
                session.add(dec)

            if item.get("execution_status") == "simulated_succeeded":
                sim = SimulatedExecution(
                    execution_id=f"exec_{item['case_id'].lower().replace('-', '_')}",
                    request_id=req_id,
                    idempotency_key=f"idem_{item['case_id'].lower().replace('-', '_')}",
                    retry_count=0,
                    result_status="simulated_succeeded",
                    amount_centavos=item["amount_centavos"],
                    executed_at_utc=now,
                )
                session.add(sim)

            count += 1

    await session.flush()
    logger.info("Đã nạp %d Action Requests.", count)
    return count


async def seed_support_cases(session: AsyncSession) -> int:
    """Nạp các hồ sơ ca khiếu nại mẫu cho Support Agent."""
    cases_data = [
        {
            "case_id": "case_demo_001",
            "order_id": "00010242fe8c5a6d1ba2dd792cb16214",
            "principal_id": "princ_cust_01",
            "issue_type": "late_delivery",
            "notes": "Khách hàng khiếu nại giao hàng quá hạn 5 ngày so với dự kiến. Cần kiểm tra với đơn vị vận chuyển.",
            "status": "open",
        },
        {
            "case_id": "case_demo_002",
            "order_id": "00018f77f2f0320c557190d7a144bdd3",
            "principal_id": "princ_cust_02",
            "issue_type": "damaged_item",
            "notes": "Khách báo kiện hàng bị móp méo khi nhận. Đã yêu cầu gửi ảnh bằng chứng qua email.",
            "status": "in_progress",
        },
        {
            "case_id": "case_demo_003",
            "order_id": "000229ec398224ef6ca0657da4fc703e",
            "principal_id": "princ_cust_03",
            "issue_type": "cancellation_request",
            "notes": "Khách đặt nhầm kích cỡ sản phẩm, yêu cầu hủy đơn khi trạng thái vẫn đang xử lý.",
            "status": "resolved",
        },
    ]

    count = 0
    now = utc_now()
    for item in cases_data:
        stmt = select(SupportCase).where(SupportCase.case_id == item["case_id"])
        existing = (await session.execute(stmt)).scalar_one_or_none()
        if existing is None:
            c = SupportCase(
                case_id=item["case_id"],
                order_id=item["order_id"],
                principal_id=item["principal_id"],
                issue_type=item["issue_type"],
                source="customer",
                status=item["status"],
                notes=item["notes"],
                created_at_utc=now,
                updated_at_utc=now,
            )
            session.add(c)
            count += 1

    await session.flush()
    logger.info("Đã nạp %d Support Cases.", count)
    return count


async def main(include_demo_requests: bool = False):
    logger.info("=== Bắt đầu nạp dữ liệu vào PostgreSQL ===")
    async with transaction_scope() as session:
        # 1. Dataset Release
        await seed_dataset_release(session)

        # 2. Principals
        await seed_principals(session)

        # 3. Orders, Items, Payments
        await seed_orders(session)

        # 4. Scenarios
        await seed_scenarios(session)

        # 5. Policies
        corpus_path = DATA_DIR / "policies" / "policy_corpus.json"
        if corpus_path.exists():
            clauses_count = await load_corpus_into_db(session, corpus_path)
            logger.info("Đã nạp %d điều khoản chính sách PolicyClauses.", clauses_count)

        # 6. Action Requests & Support Cases (Chỉ nạp khi bật cờ --include-demo-requests)
        if include_demo_requests:
            await seed_action_requests(session)
            await seed_support_cases(session)
        else:
            logger.info("Bỏ qua nạp demo Action Requests và Support Cases theo cấu hình.")

    logger.info("=== Hoàn tất nạp dữ liệu vào PostgreSQL thành công! ===")


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Nạp dữ liệu vào cơ sở dữ liệu PostgreSQL")
    parser.add_argument(
        "--include-demo-requests",
        action="store_true",
        default=False,
        help="Nạp các yêu cầu duyệt và ca khiếu nại demo mẫu (mặc định: False)",
    )
    args = parser.parse_args()
    asyncio.run(main(include_demo_requests=args.include_demo_requests))
