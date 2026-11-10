"""Tạo tài khoản trình diễn — M0-13.

Tạo ít nhất 3 khách hàng, 1 nhân viên hỗ trợ, 1 người duyệt và 1 người vận hành.
Băm mật khẩu bằng Argon2 (pwdlib).
Không dùng ID Olist làm mật khẩu hoặc thông tin xác thực.
"""

import csv
import json
import sys
from pathlib import Path

from pwdlib import PasswordHash

if sys.stdout and hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

ROOT = Path(__file__).resolve().parents[1]
OUTPUT_PATH = ROOT / "data" / "demo" / "accounts.json"

password_hasher = PasswordHash.recommended()
DEMO_PASSWORD = "DemoPassword@2026!"

ACCOUNTS_DATA = [
    {
        "principal_id": "princ_cust_01",
        "username": "customer_1",
        "plain_password": DEMO_PASSWORD,
        "role": "customer",
        "full_name": "Ana Silva",
        "description": "Khách hàng 1: có các đơn hàng bình thường và giao trễ",
    },
    {
        "principal_id": "princ_cust_02",
        "username": "customer_2",
        "plain_password": DEMO_PASSWORD,
        "role": "customer",
        "full_name": "Carlos Souza",
        "description": "Khách hàng 2: có đơn hàng đang xử lý (processing) đủ điều kiện hủy",
    },
    {
        "principal_id": "princ_cust_03",
        "username": "customer_3",
        "plain_password": DEMO_PASSWORD,
        "role": "customer",
        "full_name": "Mariana Costa",
        "description": "Khách hàng 3: có đơn đã hủy đủ điều kiện hoàn tiền",
    },
    {
        "principal_id": "princ_cust_04",
        "username": "customer_4",
        "plain_password": DEMO_PASSWORD,
        "role": "customer",
        "full_name": "Lucas Lima",
        "description": "Khách hàng 4: dùng để kiểm tra thử truy cập chéo tài khoản",
    },
    {
        "principal_id": "princ_agent_01",
        "username": "agent_1",
        "plain_password": DEMO_PASSWORD,
        "role": "support_agent",
        "full_name": "Thiago Santos",
        "customer_id_mapping": None,
        "description": "Nhân viên hỗ trợ: xem ca khiếu nại, lịch sử và ghi chú",
    },
    {
        "principal_id": "princ_approver_01",
        "username": "approver_1",
        "plain_password": DEMO_PASSWORD,
        "role": "approver",
        "full_name": "Patricia Oliveira",
        "customer_id_mapping": None,
        "description": "Người duyệt: xem danh sách đề nghị hoàn tiền và quyết định duyệt/từ chối",
    },
    {
        "principal_id": "princ_operator_01",
        "username": "operator_1",
        "plain_password": DEMO_PASSWORD,
        "role": "operator",
        "full_name": "System Operator",
        "customer_id_mapping": None,
        "description": "Người vận hành: quản trị hệ thống, đặt lại dữ liệu trình diễn",
    },
]


def generate_accounts(
    fixtures_dir: Path = ROOT / "data" / "fixtures", output_path: Path = OUTPUT_PATH
):
    with (fixtures_dir / "orders.csv").open(encoding="utf-8", newline="") as f:
        orders = sorted(csv.DictReader(f), key=lambda r: r["order_id"])
    mappings = {}
    for i, status in enumerate(("shipped", "processing", "canceled", "delivered"), 1):
        order = next(r for r in orders if r["order_status"] == status)
        mappings[f"customer_{i}"] = order["customer_id"]
    accounts_list = []
    for item in ACCOUNTS_DATA:
        p_hash = password_hasher.hash(item["plain_password"])
        entry = {
            "principal_id": item["principal_id"],
            "username": item["username"],
            "password_hash": p_hash,
            "role": item["role"],
            "full_name": item["full_name"],
            "customer_id_mapping": mappings.get(item["username"]),
            "description": item["description"],
        }
        accounts_list.append(entry)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "version": "1.0",
        "default_demo_password": DEMO_PASSWORD,
        "accounts": accounts_list,
    }
    with output_path.open("w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2, ensure_ascii=False)

    return payload


def main():
    print("Bắt đầu tạo tài khoản trình diễn (M0-13)...")
    payload = generate_accounts()
    print(f"Đã tạo {len(payload['accounts'])} tài khoản trình diễn tại {OUTPUT_PATH}")
    for acc in payload["accounts"]:
        print(f"- {acc['username']} ({acc['role']}): {acc['full_name']}")


if __name__ == "__main__":
    main()
