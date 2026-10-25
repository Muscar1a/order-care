"""Kiểm thử tài khoản trình diễn và phân quyền — M0-13, FR-01, NFR-05."""

import json
from pathlib import Path
import pytest
from order_care.core.accounts import AccountRegistry, Principal, DEFAULT_DEMO_PASSWORD, ACCOUNTS_JSON_PATH

ROOT = Path(__file__).resolve().parents[1]


def test_demo_accounts_minimum_requirements():
    """Có ít nhất 3 khách, 1 nhân viên và 1 người duyệt; không dùng ID Olist làm xác thực."""
    registry = AccountRegistry()
    assert len(registry._principals_by_username) >= 5

    customers = [p for p in registry._principals_by_username.values() if p.role == "customer"]
    agents = [p for p in registry._principals_by_username.values() if p.role == "support_agent"]
    approvers = [p for p in registry._principals_by_username.values() if p.role == "approver"]
    operators = [p for p in registry._principals_by_username.values() if p.role == "operator"]

    assert len(customers) >= 3, "Phải có ít nhất 3 khách hàng"
    assert len(agents) >= 1, "Phải có ít nhất 1 nhân viên hỗ trợ"
    assert len(approvers) >= 1, "Phải có ít nhất 1 người duyệt"
    assert len(operators) >= 1, "Phải có ít nhất 1 người vận hành"


def test_authentication_and_password_hashing():
    """Kiểm tra xác thực mật khẩu qua Argon2."""
    registry = AccountRegistry()

    # Đúng mật khẩu
    p_cust1 = registry.verify_credentials("customer_1", DEFAULT_DEMO_PASSWORD)
    assert p_cust1 is not None
    assert p_cust1.role == "customer"
    assert p_cust1.customer_id_mapping

    # Sai mật khẩu
    p_wrong = registry.verify_credentials("customer_1", "WrongPassword!")
    assert p_wrong is None

    # Không dùng ID Olist làm mật khẩu
    p_olist_cred = registry.verify_credentials("customer_1", "9ef432eb6251297304e76186b10a928d")
    assert p_olist_cred is None


def test_cross_customer_isolation_and_role_permissions():
    """Khách không được xem đơn khách khác; chỉ approver mới được duyệt; chỉ operator mới được reset."""
    registry = AccountRegistry()

    cust1 = registry.get_by_username("customer_1")
    cust2 = registry.get_by_username("customer_2")
    agent = registry.get_by_username("agent_1")
    approver = registry.get_by_username("approver_1")
    operator = registry.get_by_username("operator_1")

    # 1. Truy cập đơn hàng
    # Khách 1 truy cập đơn của mình -> Cho phép
    assert registry.can_access_order(cust1, cust1.customer_id_mapping) is True
    # Khách 1 truy cập đơn của khách 2 -> Từ chối
    assert registry.can_access_order(cust1, cust2.customer_id_mapping) is False

    # Nhân viên và người duyệt truy cập được để hỗ trợ/xem xét
    assert registry.can_access_order(agent, cust1.customer_id_mapping) is True
    assert registry.can_access_order(approver, cust1.customer_id_mapping) is True

    # 2. Quyền duyệt
    assert registry.can_decide_approval(cust1) is False
    assert registry.can_decide_approval(agent) is False
    assert registry.can_decide_approval(approver) is True

    # 3. Quyền đặt lại môi trường
    assert registry.can_reset_demo(cust1) is False
    assert registry.can_reset_demo(approver) is False
    assert registry.can_reset_demo(operator) is True
