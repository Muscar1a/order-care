"""Lệnh đặt lại dữ liệu vận hành trình diễn — M0-09, NFR-07.

Đặc điểm:
- Xóa sạch dữ liệu vận hành (hội thoại, tin nhắn, hồ sơ, đề nghị, duyệt, thực thi, kiểm toán).
- Không chạm hoặc sửa đổi tệp Olist gốc (kiểm tra SHA-256 đối chiếu).
- Chỉ người vận hành (operator) có quyền thực thi.
"""

import json
import sys
from pathlib import Path

if sys.stdout and hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from order_care.core.data_layer import reset_operational_layer


def main():
    print("Bắt đầu đặt lại tầng dữ liệu vận hành trình diễn...")
    result = reset_operational_layer()
    print("Đặt lại thành công:")
    print(f"- Thời điểm UTC: {result['timestamp_utc']}")
    print(f"- Bảng đã xóa: {result['cleared_operational_tables']}")
    print(f"- Dữ liệu gốc Olist không đổi: {result['raw_data_unmodified']}")


if __name__ == "__main__":
    main()
