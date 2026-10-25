"""Quản lý tài khoản, danh tính và phân quyền — M0-13, FR-01, NFR-05."""

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional
from pwdlib import PasswordHash

ROOT = Path(__file__).resolve().parents[2]
ACCOUNTS_JSON_PATH = ROOT / "data" / "demo" / "accounts.json"
DEFAULT_DEMO_PASSWORD = "DemoPassword@2026!"

password_hasher = PasswordHash.recommended()


@dataclass
class Principal:
    principal_id: str
    username: str
    password_hash: str
    role: str  # 'customer', 'support_agent', 'approver', 'operator'
    full_name: str
    customer_id_mapping: Optional[str] = None


class AccountRegistry:
    def __init__(self, accounts_path: Path = ACCOUNTS_JSON_PATH):
        self.accounts_path = accounts_path
        self._principals_by_username: Dict[str, Principal] = {}
        self._principals_by_id: Dict[str, Principal] = {}
        self.load()

    def load(self):
        if not self.accounts_path.exists():
            return
        with self.accounts_path.open(encoding="utf-8") as f:
            data = json.load(f)
        for item in data.get("accounts", []):
            p = Principal(
                principal_id=item["principal_id"],
                username=item["username"],
                password_hash=item["password_hash"],
                role=item["role"],
                full_name=item["full_name"],
                customer_id_mapping=item.get("customer_id_mapping"),
            )
            self._principals_by_username[p.username] = p
            self._principals_by_id[p.principal_id] = p

    def get_by_username(self, username: str) -> Optional[Principal]:
        return self._principals_by_username.get(username)

    def get_by_id(self, principal_id: str) -> Optional[Principal]:
        return self._principals_by_id.get(principal_id)

    def verify_credentials(self, username: str, plain_password: str) -> Optional[Principal]:
        principal = self.get_by_username(username)
        if principal is None:
            return None
        if password_hasher.verify(plain_password, principal.password_hash):
            return principal
        return None

    def can_access_order(self, principal: Principal, order_customer_id: str) -> bool:
        """Kiểm tra quyền truy cập đơn hàng theo vai trò và danh tính."""
        if principal.role in ("support_agent", "approver", "operator"):
            return True
        if principal.role == "customer":
            return principal.customer_id_mapping == order_customer_id
        return False

    def can_decide_approval(self, principal: Principal) -> bool:
        """Chỉ vai trò 'approver' mới có quyền duyệt đề nghị."""
        return principal.role == "approver"

    def can_reset_demo(self, principal: Principal) -> bool:
        """Chỉ vai trò 'operator' mới có quyền đặt lại môi trường trình diễn."""
        return principal.role == "operator"
