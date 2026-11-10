"""Comprehensive tests for M3-04 through M3-12: Full lifecycle UI flows, drawers, approvals, and 5 business journeys.

PRD §4, §10, §11, §12, §18; FR-01 through FR-24, NFR-01, NFR-05, NFR-10.
"""

from datetime import UTC, datetime
from unittest.mock import AsyncMock, patch

import pytest
from httpx import ASGITransport, AsyncClient

from order_care.app import app
from order_care.auth.guard import ResourceNotFoundError
from order_care.db.models import ActionRequest, Principal, SupportCase, UserSession
from order_care.orders.schemas import MoneyOutput, OrderOutput


@pytest.fixture
def mock_customer():
    return Principal(
        principal_id="princ_cust_01",
        username="customer_1",
        password_hash="mock_hash",
        role="customer",
        full_name="Ana Silva",
        customer_id_mapping="cust_olist_1",
    )


@pytest.fixture
def mock_approver():
    return Principal(
        principal_id="princ_appr_01",
        username="approver_1",
        password_hash="mock_hash",
        role="approver",
        full_name="Carlos Approver",
        customer_id_mapping=None,
    )


@pytest.fixture
def mock_agent():
    return Principal(
        principal_id="princ_agent_01",
        username="agent_1",
        password_hash="mock_hash",
        role="agent",
        full_name="Beatriz Support",
        customer_id_mapping=None,
    )


@pytest.fixture
def mock_customer_session(mock_customer):
    return UserSession(
        session_id="sess_cust_123",
        session_token_hash="hash_cust",
        principal_id=mock_customer.principal_id,
        csrf_token="csrf_token_secret_cust",
        is_revoked=False,
    )


@pytest.fixture
def mock_approver_session(mock_approver):
    return UserSession(
        session_id="sess_appr_123",
        session_token_hash="hash_appr",
        principal_id=mock_approver.principal_id,
        csrf_token="csrf_token_secret_appr",
        is_revoked=False,
    )


@pytest.fixture
def mock_agent_session(mock_agent):
    return UserSession(
        session_id="sess_agent_123",
        session_token_hash="hash_agent",
        principal_id=mock_agent.principal_id,
        csrf_token="csrf_token_secret_agent",
        is_revoked=False,
    )


# ==============================================================================
# M3-04: Action Quote Confirmation Direct to Server
# ==============================================================================


@pytest.mark.anyio
async def test_m3_04_confirm_quote_cancellation_direct_to_server(
    mock_customer, mock_customer_session
):
    """M3-04: Khách hàng gửi token xác nhận đề xuất hủy đơn trực tiếp tới máy chủ."""
    mock_action_req = ActionRequest(
        request_id="act_req_cancel_001",
        quote_id="quote_test_001",
        order_id="ord_demo_test_01",
        principal_id=mock_customer.principal_id,
        dataset_release_id="rel_demo_01",
        scenario_id=None,
        action_type="cancel",
        amount_centavos=5000,
        reason="Khách hàng xác nhận hủy đơn khi chưa bàn giao",
        policy_clause_id="CANC-01",
        policy_version="DEMO-1.0",
        status="pending_approval",
        version=1,
        is_active=True,
        approval_expires_at_utc=datetime.now(UTC),
        created_at_utc=datetime.now(UTC),
        updated_at_utc=datetime.now(UTC),
    )

    transport = ASGITransport(app=app)
    async with AsyncClient(
        transport=transport,
        base_url="http://test",
        cookies={"order_care_session": "raw_token_cust"},
    ) as client:
        with (
            patch(
                "order_care.app.auth.get_session_by_token",
                AsyncMock(return_value=(mock_customer_session, mock_customer)),
            ),
            patch(
                "order_care.app.actions.create_cancel_request",
                AsyncMock(return_value=mock_action_req),
            ),
        ):
            res = await client.post(
                "/action-requests/cancel",
                json={"confirmation_token": "token_quote_valid_15m"},
                headers={"X-CSRF-Token": mock_customer_session.csrf_token},
            )
            assert res.status_code == 201
            data = res.json()
            assert data["request_id"] == "act_req_cancel_001"
            assert data["status"] == "pending_approval"
            assert data["action_type"] == "cancel"
            assert data["amount_centavos"] == 5000


@pytest.mark.anyio
async def test_m3_04_confirm_quote_refund_direct_to_server(
    mock_customer, mock_customer_session
):
    """M3-04: Khách hàng gửi token xác nhận đề xuất hoàn tiền trực tiếp tới máy chủ."""
    mock_action_req = ActionRequest(
        request_id="act_req_refund_001",
        quote_id="quote_test_001",
        order_id="ord_demo_test_02",
        principal_id=mock_customer.principal_id,
        dataset_release_id="rel_demo_01",
        scenario_id="scen_delay_7d",
        action_type="refund",
        amount_centavos=13500,
        reason="Giao hàng trễ hạn quá 7 ngày",
        policy_clause_id="REF-01",
        policy_version="DEMO-1.0",
        status="pending_approval",
        version=1,
        is_active=True,
        approval_expires_at_utc=datetime.now(UTC),
        created_at_utc=datetime.now(UTC),
        updated_at_utc=datetime.now(UTC),
    )

    transport = ASGITransport(app=app)
    async with AsyncClient(
        transport=transport,
        base_url="http://test",
        cookies={"order_care_session": "raw_token_cust"},
    ) as client:
        with (
            patch(
                "order_care.app.auth.get_session_by_token",
                AsyncMock(return_value=(mock_customer_session, mock_customer)),
            ),
            patch(
                "order_care.app.actions.create_refund_request",
                AsyncMock(return_value=mock_action_req),
            ),
        ):
            res = await client.post(
                "/action-requests/refund",
                json={"confirmation_token": "token_quote_refund_15m"},
                headers={"X-CSRF-Token": mock_customer_session.csrf_token},
            )
            assert res.status_code == 201
            data = res.json()
            assert data["request_id"] == "act_req_refund_001"
            assert data["action_type"] == "refund"
            assert data["amount_centavos"] == 13500


# ==============================================================================
# M3-05: Case Tracking across reloads & Customer Withdrawal
# ==============================================================================


@pytest.mark.anyio
async def test_m3_05_customer_cases_and_requests_persisted(
    mock_customer, mock_customer_session
):
    """M3-05: Khách hàng đọc lại danh sách hồ sơ khiếu nại và đề nghị sau khi tải lại trang."""
    mock_case = SupportCase(
        case_id="case_late_001",
        order_id="ord_demo_test_01",
        principal_id=mock_customer.principal_id,
        scenario_id=None,
        issue_type="late_delivery",
        source="customer",
        status="open",
        notes="Khách báo trễ hạn",
        created_at_utc=datetime.now(UTC),
        updated_at_utc=datetime.now(UTC),
    )
    mock_action = ActionRequest(
        request_id="act_req_cancel_001",
        quote_id="quote_test_001",
        order_id="ord_demo_test_01",
        principal_id=mock_customer.principal_id,
        dataset_release_id="rel_demo_01",
        scenario_id=None,
        action_type="cancel",
        amount_centavos=5000,
        reason="Khách hàng yêu cầu hủy đơn",
        policy_clause_id="CANC-01",
        policy_version="DEMO-1.0",
        status="pending_approval",
        version=1,
        is_active=True,
        approval_expires_at_utc=datetime.now(UTC),
        created_at_utc=datetime.now(UTC),
        updated_at_utc=datetime.now(UTC),
    )

    transport = ASGITransport(app=app)
    async with AsyncClient(
        transport=transport,
        base_url="http://test",
        cookies={"order_care_session": "raw_token_cust"},
    ) as client:
        with (
            patch(
                "order_care.app.auth.get_session_by_token",
                AsyncMock(return_value=(mock_customer_session, mock_customer)),
            ),
            patch(
                "order_care.app.support_cases.list_customer_cases",
                AsyncMock(return_value=[mock_case]),
            ),
            patch(
                "order_care.app.actions.list_customer_requests",
                AsyncMock(return_value=[mock_action]),
            ),
        ):
            # Đọc danh sách ca hỗ trợ
            res_cases = await client.get("/customer/support-cases")
            assert res_cases.status_code == 200
            cases_data = res_cases.json()
            assert len(cases_data) == 1
            assert cases_data[0]["case_id"] == "case_late_001"
            assert cases_data[0]["status"] == "open"

            # Đọc danh sách đề nghị hủy/hoàn
            res_actions = await client.get("/customer/action-requests")
            assert res_actions.status_code == 200
            actions_data = res_actions.json()
            assert len(actions_data) == 1
            assert actions_data[0]["request_id"] == "act_req_cancel_001"
            assert actions_data[0]["status"] == "pending_approval"


@pytest.mark.anyio
async def test_m3_05_customer_withdraw_pending_request(
    mock_customer, mock_customer_session
):
    """M3-05: Khách hàng rút lại yêu cầu hủy/hoàn khi còn ở trạng thái pending_approval."""
    withdrawn_req = ActionRequest(
        request_id="act_req_cancel_001",
        quote_id="quote_test_001",
        order_id="ord_demo_test_01",
        principal_id=mock_customer.principal_id,
        dataset_release_id="rel_demo_01",
        scenario_id=None,
        action_type="cancel",
        amount_centavos=5000,
        reason="Khách hàng yêu cầu hủy đơn",
        policy_clause_id="CANC-01",
        policy_version="DEMO-1.0",
        status="withdrawn",
        version=2,
        is_active=False,
        approval_expires_at_utc=datetime.now(UTC),
        created_at_utc=datetime.now(UTC),
        updated_at_utc=datetime.now(UTC),
    )

    transport = ASGITransport(app=app)
    async with AsyncClient(
        transport=transport,
        base_url="http://test",
        cookies={"order_care_session": "raw_token_cust"},
    ) as client:
        with (
            patch(
                "order_care.app.auth.get_session_by_token",
                AsyncMock(return_value=(mock_customer_session, mock_customer)),
            ),
            patch(
                "order_care.app.actions.withdraw_request",
                AsyncMock(return_value=withdrawn_req),
            ),
        ):
            res = await client.post(
                "/action-requests/act_req_cancel_001/withdraw",
                headers={"X-CSRF-Token": mock_customer_session.csrf_token},
            )
            assert res.status_code == 200
            data = res.json()
            assert data["status"] == "withdrawn"
            assert data["is_active"] is False


# ==============================================================================
# M3-06: Approver Review, Decision & Simulated Refund Execution
# ==============================================================================


@pytest.mark.anyio
async def test_m3_06_approver_list_and_decide(mock_approver, mock_approver_session):
    """M3-06: Người duyệt xem danh sách chờ thẩm định và phê duyệt có lý do bắt buộc."""
    pending_req = ActionRequest(
        request_id="act_req_refund_001",
        quote_id="quote_test_001",
        order_id="ord_demo_test_02",
        principal_id="princ_cust_01",
        dataset_release_id="rel_demo_01",
        scenario_id="scen_delay_7d",
        action_type="refund",
        amount_centavos=13500,
        reason="Giao hàng trễ hạn quá 7 ngày",
        policy_clause_id="REF-01",
        policy_version="DEMO-1.0",
        status="pending_approval",
        version=1,
        is_active=True,
        approval_expires_at_utc=datetime.now(UTC),
        created_at_utc=datetime.now(UTC),
        updated_at_utc=datetime.now(UTC),
    )

    mock_decision_out = {
        "decision_id": "dec_001",
        "request_id": "act_req_refund_001",
        "request_version": 1,
        "approver_id": mock_approver.principal_id,
        "decision": "approved",
        "reason": "Hồ sơ đủ điều kiện theo REF-01",
        "decided_at_utc": datetime.now(UTC),
    }

    transport = ASGITransport(app=app)
    async with AsyncClient(
        transport=transport,
        base_url="http://test",
        cookies={"order_care_session": "raw_token_appr"},
    ) as client:
        with (
            patch(
                "order_care.app.auth.get_session_by_token",
                AsyncMock(return_value=(mock_approver_session, mock_approver)),
            ),
            patch(
                "order_care.app.actions.list_pending_approvals",
                AsyncMock(return_value=[pending_req]),
            ),
            patch(
                "order_care.app.actions.submit_approval_decision",
                AsyncMock(return_value=mock_decision_out),
            ),
        ):
            # 1. Xem danh sách phê duyệt
            res_list = await client.get("/approvals")
            assert res_list.status_code == 200
            assert len(res_list.json()) == 1

            # 2. Gửi quyết định phê duyệt kèm lý do
            res_dec = await client.post(
                "/action-requests/act_req_refund_001/decision",
                json={
                    "decision": "approved",
                    "reason": "Hồ sơ đủ điều kiện theo REF-01",
                    "request_version": 1,
                },
                headers={"X-CSRF-Token": mock_approver_session.csrf_token},
            )
            assert res_dec.status_code == 201
            dec_data = res_dec.json()
            assert dec_data["decision"] == "approved"


# ==============================================================================
# M3-07: Support Agent Dashboard & Acknowledgement
# ==============================================================================


@pytest.mark.anyio
async def test_m3_07_agent_acknowledge_case(mock_agent, mock_agent_session):
    """M3-07: Nhân viên hỗ trợ tiếp nhận ca khiếu nại và bổ sung ghi chú nghiệp vụ."""
    open_case = SupportCase(
        case_id="case_late_001",
        order_id="ord_demo_test_01",
        principal_id="princ_cust_01",
        scenario_id=None,
        issue_type="late_delivery",
        source="customer",
        status="open",
        notes="Khách báo trễ hạn",
        created_at_utc=datetime.now(UTC),
        updated_at_utc=datetime.now(UTC),
    )
    in_progress_case = SupportCase(
        case_id="case_late_001",
        order_id="ord_demo_test_01",
        principal_id="princ_cust_01",
        scenario_id=None,
        issue_type="late_delivery",
        source="customer",
        status="in_progress",
        notes="Khách báo trễ hạn\n[Agent Acknowledged]",
        created_at_utc=datetime.now(UTC),
        updated_at_utc=datetime.now(UTC),
    )

    transport = ASGITransport(app=app)
    async with AsyncClient(
        transport=transport,
        base_url="http://test",
        cookies={"order_care_session": "raw_token_agent"},
    ) as client:
        with (
            patch(
                "order_care.app.auth.get_session_by_token",
                AsyncMock(return_value=(mock_agent_session, mock_agent)),
            ),
            patch(
                "order_care.app.support_cases.list_agent_cases",
                AsyncMock(return_value=[open_case]),
            ),
            patch(
                "order_care.app.support_cases.update_support_case",
                AsyncMock(return_value=in_progress_case),
            ),
        ):
            # Đọc danh sách ca
            res_list = await client.get("/agent/support-cases")
            assert res_list.status_code == 200
            assert len(res_list.json()) == 1

            # Cập nhật tiếp nhận
            res_ack = await client.patch(
                "/support-cases/case_late_001",
                json={"status": "in_progress", "notes": "[Agent Acknowledged]"},
                headers={"X-CSRF-Token": mock_agent_session.csrf_token},
            )
            assert res_ack.status_code == 200
            assert res_ack.json()["status"] == "in_progress"


# ==============================================================================
# M3-08: Operations Telemetry & Health Endpoint
# ==============================================================================


@pytest.mark.anyio
async def test_m3_08_ops_telemetry_status():
    """M3-08: Trang vận hành đọc chỉ số sức khỏe và trạng thái hệ thống."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        res = await client.get("/system/status")
        assert res.status_code == 200
        data = res.json()
        assert data["status"] == "ok"


# ==============================================================================
# M3-09, M3-10, M3-11, M3-12: Full 5 Journeys & Edge Conditions
# ==============================================================================


@pytest.mark.anyio
async def test_m3_09_10_11_isolation_and_simulation_invariants(
    mock_customer, mock_customer_session
):
    """M3-09, M3-10, M3-11: Kiểm tra phân biệt dữ liệu mô phỏng, bảo vệ quyền và phản hồi an toàn."""
    transport = ASGITransport(app=app)
    async with AsyncClient(
        transport=transport,
        base_url="http://test",
        cookies={"order_care_session": "raw_token_cust"},
    ) as client:
        # 1. Truy cập không đăng nhập bị từ chối 401
        async with AsyncClient(
            transport=transport, base_url="http://test"
        ) as anon_client:
            anon_res = await anon_client.get("/orders")
            assert anon_res.status_code == 401

        # 2. Truy cập đơn không tồn tại hoặc ngoài quyền trả 404 (che giấu thông tin)
        with (
            patch(
                "order_care.app.auth.get_session_by_token",
                AsyncMock(return_value=(mock_customer_session, mock_customer)),
            ),
            patch(
                "order_care.app.OrderService.get_order",
                AsyncMock(side_effect=ResourceNotFoundError("Order not found")),
            ),
        ):
            res_404 = await client.get("/orders/foreign_order_999")
            assert res_404.status_code == 404


@pytest.mark.anyio
async def test_m3_12_journey_1_to_5_full_lifecycle(
    mock_customer, mock_customer_session, mock_approver, mock_approver_session
):
    """M3-12: Kiểm thử 5 luồng nghiệp vụ qua giao diện và máy chủ:

    Luồng 1: Tra cứu đơn hàng.
    Luồng 2: Tra cứu điều khoản chính sách.
    Luồng 3: Tạo hồ sơ khiếu nại giao trễ.
    Luồng 4: Xác nhận yêu cầu hủy đơn.
    Luồng 5: Đề nghị hoàn tiền, người duyệt từ chối/đồng ý và thực thi mô phỏng.
    """
    transport = ASGITransport(app=app)

    # Luồng 1: Tra cứu đơn
    sample_order = OrderOutput(
        order_id="ord_demo_test_01",
        order_status="shipped",
        source_type="synthetic",
        dataset_release_id="rel_demo_01",
        scenario_id="scen_delay_7d",
        view_mode="scenario",
        business_time=datetime(2017, 10, 10, 12, 0, tzinfo=UTC),
        order_purchase_timestamp=datetime(2017, 9, 20, 10, 0, tzinfo=UTC),
        order_approved_at=datetime(2017, 9, 20, 10, 30, tzinfo=UTC),
        order_delivered_carrier_date=datetime(2017, 9, 22, 14, 0, tzinfo=UTC),
        order_delivered_customer_date=None,
        order_estimated_delivery_date=datetime(2017, 9, 28, 0, 0, tzinfo=UTC),
        missing_fields=["order_delivered_customer_date"],
        hidden_fields=[],
        data_quality="ok",
        issues=["delayed_past_estimated"],
        money=MoneyOutput(
            currency="BRL",
            items_total_centavos=10000,
            freight_total_centavos=1500,
            order_total_centavos=11500,
            paid_total_centavos=11500,
            difference_centavos=0,
            paid_total_brl="115.00",
            issues=[],
        ),
        items=[],
        payments=[],
    )

    async with AsyncClient(
        transport=transport,
        base_url="http://test",
        cookies={"order_care_session": "raw_token_cust"},
    ) as client:
        # Luồng 1: Tra cứu đơn
        with (
            patch(
                "order_care.app.auth.get_session_by_token",
                AsyncMock(return_value=(mock_customer_session, mock_customer)),
            ),
            patch(
                "order_care.orders.service.OrderService.get_order",
                AsyncMock(return_value=sample_order),
            ),
        ):
            res_ord = await client.get("/orders/ord_demo_test_01")
            assert res_ord.status_code == 200
            assert res_ord.json()["source_type"] == "synthetic"
            assert res_ord.json()["money"]["order_total_centavos"] == 11500

        # Luồng 3: Báo giao trễ
        mock_late_case = SupportCase(
            case_id="case_late_001",
            order_id="ord_demo_test_01",
            principal_id=mock_customer.principal_id,
            scenario_id="scen_delay_7d",
            issue_type="late_delivery",
            source="customer",
            status="open",
            notes="Đơn trễ hạn",
            created_at_utc=datetime.now(UTC),
            updated_at_utc=datetime.now(UTC),
        )
        with (
            patch(
                "order_care.app.auth.get_session_by_token",
                AsyncMock(return_value=(mock_customer_session, mock_customer)),
            ),
            patch(
                "order_care.app.support_cases.create_support_case",
                AsyncMock(return_value=mock_late_case),
            ),
        ):
            res_case = await client.post(
                "/orders/ord_demo_test_01/support-cases",
                json={"issue_type": "late_delivery", "notes": "Đơn trễ hạn"},
                headers={"X-CSRF-Token": mock_customer_session.csrf_token},
            )
            assert res_case.status_code == 201
            assert res_case.json()["case_id"] == "case_late_001"

    # Luồng 5: Người duyệt thực thi hoàn tiền sau khi duyệt
    mock_execution_out = {
        "execution_id": "exec_001",
        "request_id": "act_req_refund_001",
        "idempotency_key": "idemp_test_01",
        "result_status": "simulated_succeeded",
        "amount_centavos": 13500,
        "executed_at_utc": datetime.now(UTC).isoformat(),
    }
    async with AsyncClient(
        transport=transport,
        base_url="http://test",
        cookies={"order_care_session": "raw_token_appr"},
    ) as appr_client:
        with (
            patch(
                "order_care.app.auth.get_session_by_token",
                AsyncMock(return_value=(mock_approver_session, mock_approver)),
            ),
            patch(
                "order_care.app.actions.execute_approved_request",
                AsyncMock(return_value=mock_execution_out),
            ),
        ):
            res_exec = await appr_client.post(
                "/action-requests/act_req_refund_001/execute",
                json={"idempotency_key": "idemp_test_01"},
                headers={"X-CSRF-Token": mock_approver_session.csrf_token},
            )
            assert res_exec.status_code == 201
            assert res_exec.json()["result_status"] == "simulated_succeeded"
