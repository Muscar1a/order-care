"""Xác định dữ liệu Olist dùng được cho từng luồng nghiệp vụ — M0-07.

Phân loại 99.441 đơn Olist theo các luồng nghiệp vụ trong PRD:
1. Tra cứu đơn và vận chuyển (FR-04, FR-05)
2. Hỏi chính sách (FR-06)
3. Giao trễ và chưa nhận hàng (FR-09, POL-03, POL-04)
4. Hủy đơn tự phục vụ (FR-10, POL-05, POL-06)
5. Hoàn tiền toàn đơn (FR-11, POL-04, POL-07, POL-11)
6. Chuyển nhân viên / Cần xem xét (FR-07, FR-17, POL-08, POL-09)
"""

import json
import sys
from collections import Counter
from datetime import datetime
from decimal import Decimal, localcontext
from pathlib import Path

if sys.stdout and hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

if __package__:
    from .olist_csv import verified_rows
else:
    from olist_csv import verified_rows


ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "data"
RAW_DIR = DATA_DIR / "raw" / "olist"
MANIFEST_PATH = DATA_DIR / "olist-manifest.json"
REPORT_JSON = DATA_DIR / "reports" / "olist-flow-coverage.json"
DOC_MD = (
    ROOT / "docs" / "data" / "data-flows.md"
    if (ROOT / "docs" / "data" / "data-flows.md").exists()
    else ROOT / "docs" / "data-flows.md"
)

STATUS_MAPPING = {
    "created": {
        "normalized": "created",
        "description": "Đơn vừa tạo, chưa ghi nhận thanh toán đầy đủ hoặc chưa xuất kho",
        "lifecycle_stage": "pre_fulfillment",
        "default_eligibility": "needs_review",
        "rationale": "Cả 5 đơn created trong Olist đều thiếu dòng hàng nên cần nhân viên xem xét",
    },
    "approved": {
        "normalized": "approved",
        "description": "Thanh toán đã được xác nhận, đơn đang chờ xử lý",
        "lifecycle_stage": "pre_fulfillment",
        "default_eligibility": "cancel_eligible",
        "rationale": "Chưa bàn giao đơn vị vận chuyển, tiền đối chiếu khớp (POL-05)",
    },
    "invoiced": {
        "normalized": "invoiced",
        "description": "Đã xuất hóa đơn, đang chuẩn bị đóng gói",
        "lifecycle_stage": "pre_fulfillment",
        "default_eligibility": "cannot_self_cancel",
        "rationale": "Không thuộc các trạng thái được gửi đề nghị hủy theo POL-05; chuyển nhân viên nếu cần can thiệp",
    },
    "processing": {
        "normalized": "processing",
        "description": "Đang đóng gói và xử lý tại kho người bán",
        "lifecycle_stage": "pre_fulfillment",
        "default_eligibility": "cancel_eligible",
        "rationale": "Chưa bàn giao vận chuyển, tiền đối chiếu khớp (POL-05)",
    },
    "shipped": {
        "normalized": "shipped",
        "description": "Đã bàn giao cho đơn vị vận chuyển, đang giao hàng",
        "lifecycle_stage": "in_transit",
        "default_eligibility": "cannot_cancel",
        "rationale": "Đã bàn giao vận chuyển; không thuộc hủy tự phục vụ (POL-06); có thể xét giao trễ",
    },
    "delivered": {
        "normalized": "delivered",
        "description": "Hàng đã được giao tới tay khách hàng",
        "lifecycle_stage": "completed",
        "default_eligibility": "delivered_completed",
        "rationale": "Mặc định hoàn tất giao hàng (POL-02); nếu khách báo chưa nhận/lỗi thì chuyển xác minh (POL-08)",
    },
    "canceled": {
        "normalized": "canceled",
        "description": "Đơn đã bị hủy",
        "lifecycle_stage": "canceled",
        "default_eligibility": "refund_eligible_if_paid",
        "rationale": "Đã hủy và có thanh toán hợp lệ thì đủ điều kiện hoàn tiền (POL-07)",
    },
    "unavailable": {
        "normalized": "unavailable",
        "description": "Hàng không sẵn có, đơn bị đình chỉ hoặc hủy từ phía nhà bán",
        "lifecycle_stage": "unfulfillable",
        "default_eligibility": "needs_review",
        "rationale": "Dữ liệu thiếu dòng hàng hoặc không rõ trạng thái giao dịch (POL-09)",
    },
}

SYNTHETIC_SCENARIO_REQUIREMENTS = [
    {
        "scenario_type": "active_late_delivery_sla",
        "description": "Giao trễ đang xảy ra với các mốc ranh giới ngày hẹn",
        "boundaries": [
            "business_time = est_date",
            "business_time = est_date + 1",
            "business_time = est_date + 6",
            "business_time = est_date + 7",
        ],
        "why_synthetic": "Olist là tập dữ liệu lịch sử đóng năm 2018; cần ngày nghiệp vụ giả lập để kiểm thử SLA giao trễ",
    },
    {
        "scenario_type": "disputed_delivery",
        "description": "Đơn ghi đã giao nhưng khách báo chưa nhận hàng (POL-08)",
        "boundaries": [
            "status = delivered",
            "delivered_customer_date present",
            "customer_claim = not_received",
        ],
        "why_synthetic": "Olist không có luồng khiếu nại chưa nhận hàng theo thời gian thực",
    },
    {
        "scenario_type": "defective_or_missing_items",
        "description": "Khách báo hàng lỗi, bể vỡ hoặc thiếu mặt hàng sau khi giao (POL-08)",
        "boundaries": ["status = delivered", "customer_claim = defective_item"],
        "why_synthetic": "Olist reviews chỉ có điểm số và nhận xét sau mua, không có hội thoại xử lý khiếu nại trực tiếp",
    },
    {
        "scenario_type": "concurrency_and_race_condition",
        "description": "Hai yêu cầu hủy/hoàn cạnh tranh từ hai thẻ trình duyệt trên cùng một đơn (POL-10)",
        "boundaries": ["two simultaneous action requests", "idempotency key clash"],
        "why_synthetic": "Dữ liệu tĩnh Olist không thể kích hoạt hành vi cạnh tranh tại tầng cơ sở dữ liệu",
    },
    {
        "scenario_type": "confirmation_and_approval_timeouts",
        "description": "Hết hạn xác nhận khách 15 phút và hết hạn duyệt 24 giờ",
        "boundaries": ["confirmation_window = 15m", "approval_window = 24h"],
        "why_synthetic": "Cần đồng hồ máy chủ UTC và tiến trình kích hoạt kiểm tra thời hạn",
    },
    {
        "scenario_type": "approver_rejection",
        "description": "Người duyệt từ chối đề nghị với lý do bắt buộc",
        "boundaries": ["decision = rejected", "reason != empty"],
        "why_synthetic": "Olist không có dữ liệu duyệt nội bộ của nhân viên",
    },
    {
        "scenario_type": "execution_failure_and_rollback",
        "description": "Lỗi trong quá trình mô phỏng thực thi thanh toán và khôi phục giao dịch",
        "boundaries": ["simulated_failure", "rollback_verification"],
        "why_synthetic": "Olist không có cổng thanh toán thử nghiệm để giả lập lỗi",
    },
]


def to_centavos(value: str) -> int:
    text = value.strip()
    if not text:
        return 0
    with localcontext() as ctx:
        ctx.prec = 28
        return int(Decimal(text) * 100)


def classify_flows(manifest_path: Path):
    with manifest_path.open(encoding="utf-8") as f:
        manifest = json.load(f)

    entries = {Path(entry["path"]).name: entry for entry in manifest["files"]}
    orders_info = entries["olist_orders_dataset.csv"]
    items_info = entries["olist_order_items_dataset.csv"]
    payments_info = entries["olist_order_payments_dataset.csv"]

    order_records = {}
    for row in verified_rows(DATA_DIR, orders_info):
        order_records[row["order_id"]] = {
            "order_id": row["order_id"],
            "customer_id": row["customer_id"],
            "order_status": row["order_status"],
            "order_purchase_timestamp": row["order_purchase_timestamp"],
            "order_approved_at": row["order_approved_at"],
            "order_delivered_carrier_date": row["order_delivered_carrier_date"],
            "order_delivered_customer_date": row["order_delivered_customer_date"],
            "order_estimated_delivery_date": row["order_estimated_delivery_date"],
            "items_count": 0,
            "payments_count": 0,
            "items_total": 0,
            "freight_total": 0,
            "payments_total": 0,
            "payment_types": set(),
        }

    for row in verified_rows(DATA_DIR, items_info):
        oid = row["order_id"]
        if oid in order_records:
            rec = order_records[oid]
            rec["items_count"] += 1
            rec["items_total"] += to_centavos(row["price"])
            rec["freight_total"] += to_centavos(row["freight_value"])

    for row in verified_rows(DATA_DIR, payments_info):
        oid = row["order_id"]
        if oid in order_records:
            rec = order_records[oid]
            rec["payments_count"] += 1
            rec["payments_total"] += to_centavos(row["payment_value"])
            rec["payment_types"].add(row["payment_type"])

    status_counts = Counter()
    flow_counts = {
        "lookup_all": len(order_records),
        "lookup_clean": 0,
        "self_service_cancel_eligible": 0,
        "cannot_self_cancel": 0,
        "canceled_refund_eligible": 0,
        "shipped_in_transit": 0,
        "delivered_standard": 0,
        "needs_review_total": 0,
        "needs_review_money_mismatch": 0,
        "needs_review_missing_items": 0,
        "needs_review_missing_payments": 0,
        "needs_review_status_unavailable": 0,
    }

    for _oid, rec in order_records.items():
        st = rec["order_status"]
        status_counts[st] += 1

        expected = rec["items_total"] + rec["freight_total"]
        paid = rec["payments_total"]
        has_items = rec["items_count"] > 0
        has_payments = rec["payments_count"] > 0
        money_matched = has_items and has_payments and (expected == paid)

        is_clean_lookup = money_matched and (st not in ("unavailable",))
        if is_clean_lookup:
            flow_counts["lookup_clean"] += 1

        # Self-service cancel eligibility: POL-05: created, approved, processing without carrier date
        has_carrier_date = bool(rec["order_delivered_carrier_date"].strip())
        if st in ("approved", "processing") and not has_carrier_date and money_matched:
            flow_counts["self_service_cancel_eligible"] += 1
        elif st in ("shipped", "delivered"):
            flow_counts["cannot_self_cancel"] += 1

        # Refund eligibility: POL-07: canceled order with matched payment
        if st == "canceled" and money_matched:
            flow_counts["canceled_refund_eligible"] += 1

        if st == "shipped":
            flow_counts["shipped_in_transit"] += 1

        if st == "delivered":
            if money_matched:
                flow_counts["delivered_standard"] += 1

        # Needs review breakdown (POL-09)
        needs_review = False
        if not has_payments:
            flow_counts["needs_review_missing_payments"] += 1
            needs_review = True
        elif not has_items:
            flow_counts["needs_review_missing_items"] += 1
            needs_review = True
        elif expected != paid:
            flow_counts["needs_review_money_mismatch"] += 1
            needs_review = True
        if st == "unavailable":
            flow_counts["needs_review_status_unavailable"] += 1
            needs_review = True

        if needs_review:
            flow_counts["needs_review_total"] += 1

    result = {
        "generated_at": datetime.now().isoformat(),
        "total_orders": len(order_records),
        "status_distribution": dict(status_counts),
        "status_mapping": STATUS_MAPPING,
        "flow_counts": flow_counts,
        "synthetic_scenario_requirements": SYNTHETIC_SCENARIO_REQUIREMENTS,
    }
    return result


def write_documentation(report: dict, doc_path: Path):
    counts = report["flow_counts"]
    status_dist = report["status_distribution"]

    lines = [
        "# Xác định dữ liệu dùng được cho từng luồng — M0-07",
        "",
        "Báo cáo do `scripts/classify_olist_flows.py` tạo từ 99.441 đơn Olist.",
        "Phù hợp với PRD §4, §6.1, §6.3, §6.4, §8.1 và tài liệu nghiên cứu dữ liệu §7–8.",
        "",
        "## 1. Ánh xạ trạng thái nguồn Olist sang trạng thái chuẩn hóa",
        "",
        "Olist có 8 trạng thái đơn hàng. Bảng dưới đây công bố quy tắc ánh xạ và kết quả xử lý nghiệp vụ:",
        "",
        "| Trạng thái nguồn | Số đơn | Trạng thái chuẩn hóa | Giai đoạn vòng đời | Phân loại mặc định | Cơ sở xử lý |",
        "| --- | ---: | --- | --- | --- | --- |",
    ]

    for st, count in sorted(status_dist.items(), key=lambda x: -x[1]):
        meta = STATUS_MAPPING.get(st, {})
        norm = meta.get("normalized", st)
        stage = meta.get("lifecycle_stage", "unknown")
        elig = meta.get("default_eligibility", "unknown")
        rat = meta.get("rationale", "")
        lines.append(f"| `{st}` | {count} | `{norm}` | `{stage}` | `{elig}` | {rat} |")

    lines.extend(
        [
            "",
            "## 2. Số lượng đơn dùng được cho từng luồng nghiệp vụ",
            "",
            "Bảng phân loại 99.441 đơn nguồn theo trạng thái và số học tiền.",
            "Đây là số ứng viên, chưa xác nhận đủ điều kiện hành động. Các kiểm tra",
            "thời gian, phương thức thanh toán và dòng cách ly vẫn áp dụng trước khi dùng đơn.",
            "Bản nhập hợp lệ có thể thiếu dòng hàng đã cách ly; không dùng tổng nguồn thay cho tổng bản nhập.",
            "",
            "| Luồng nghiệp vụ | Số đơn Olist thực tế | Tỷ lệ | Ghi chú điều kiện |",
            "| --- | ---: | ---: | --- |",
            f"| Tra cứu đơn (Toàn bộ) | {counts['lookup_all']} | 100% | Tất cả đơn Olist đều có thể tra cứu theo quyền chủ đơn (FR-04) |",
            f"| Tra cứu đơn (Tiền khớp, không phải unavailable) | {counts['lookup_clean']} | {counts['lookup_clean'] / counts['lookup_all'] * 100:.2f}% | Chưa kết luận mốc thời gian hoặc toàn bộ dữ liệu hợp lệ |",
            f"| Ứng viên gửi đề nghị hủy (POL-05) | {counts['self_service_cancel_eligible']} | {counts['self_service_cancel_eligible'] / counts['lookup_all'] * 100:.2f}% | Đơn ở `approved` hoặc `processing`, chưa bàn giao vận chuyển, tiền khớp; vẫn cần xác nhận và người duyệt |",
            f"| Không thuộc hủy tự phục vụ (POL-06) | {counts['cannot_self_cancel']} | {counts['cannot_self_cancel'] / counts['lookup_all'] * 100:.2f}% | Đơn `shipped` ({status_dist.get('shipped', 0)}) hoặc `delivered` ({status_dist.get('delivered', 0)}); cần chuyển nhân viên nếu muốn can thiệp |",
            f"| Ứng viên đề nghị hoàn sau hủy (POL-07) | {counts['canceled_refund_eligible']} | {counts['canceled_refund_eligible'] / counts['lookup_all'] * 100:.2f}% | Đơn đã hủy (`canceled`), tiền nguồn khớp; cần kiểm tra chất lượng và sổ tiền trước đề nghị |",
            f"| Đơn đang vận chuyển (Ứng viên giao trễ) | {counts['shipped_in_transit']} | {counts['shipped_in_transit'] / counts['lookup_all'] * 100:.2f}% | Đơn đã gửi (`shipped`), chưa có ngày giao khách hàng |",
            f"| Đơn đã giao chuẩn (POL-02) | {counts['delivered_standard']} | {counts['delivered_standard'] / counts['lookup_all'] * 100:.2f}% | Đơn đã giao (`delivered`) có tiền đối chiếu khớp |",
            f"| Tổng đơn cần nhân viên xem xét (`needs_review` / POL-09) | {counts['needs_review_total']} | {counts['needs_review_total'] / counts['lookup_all'] * 100:.2f}% | Lệch tiền, thiếu dòng hàng, thiếu thanh toán hoặc trạng thái `unavailable` |",
            "",
            "### 2.1. Phân rã các trường hợp cần nhân viên xem xét (`needs_review`)",
            "",
            "| Nguyên nhân cần xem xét | Số đơn Olist | Điều khoản áp dụng | Xử lý nghiệp vụ |",
            "| --- | ---: | --- | --- |",
            f"| Lệch tiền (mismatched) | {counts['needs_review_money_mismatch']} | POL-09, PRD §6.3 | Chuyển nhân viên; chặn tạo đề nghị hoàn tự động |",
            f"| Thiếu dòng hàng (missing items) | {counts['needs_review_missing_items']} | POL-09, PRD §6.3 | Chuyển nhân viên xác minh giỏ hàng |",
            f"| Thiếu bản ghi thanh toán | {counts['needs_review_missing_payments']} | POL-09, PRD §6.3 | Chuyển nhân viên kiểm tra cổng thanh toán |",
            f"| Trạng thái bất thường (`unavailable`) | {counts['needs_review_status_unavailable']} | POL-09, PRD §8.1 | Chuyển nhân viên; hàng không khả dụng |",
            "",
            "## 3. Các tình huống bắt buộc dùng dữ liệu giả lập",
            "",
            "Do Olist là dữ liệu lịch sử đóng (kết thúc năm 2018), các tình huống nghiệp vụ động dưới đây bắt buộc phải tạo qua dữ liệu giả lập có nhãn (`source_type=synthetic`):",
            "",
            "1. **SLA Giao trễ theo thời gian thực (POL-03, POL-04):** Đơn đang giao (`shipped`) với `business_time` được đặt tại các điểm ranh giới: đúng ngày hẹn, ngày hẹn + 1 ngày, ngày hẹn + 6 ngày, và ngày hẹn + 7 ngày (đủ điều kiện hoàn tiền).",
            "2. **Tranh chấp giao hàng (POL-08):** Đơn ghi nhận `delivered` nhưng khách báo chưa nhận được hàng, cần tạo ca hỗ trợ xác minh với hãng vận chuyển.",
            "3. **Hàng lỗi, bể vỡ hoặc thiếu phụ kiện (POL-08):** Khách báo hàng lỗi sau khi nhận hàng, hệ thống ghi nhận bằng chứng và chuyển nhân viên.",
            "4. **Cạnh tranh yêu cầu và xung đột (POL-10):** Hai yêu cầu hủy/hoàn gửi đồng thời từ hai thẻ trình duyệt hoặc trùng khóa yêu cầu.",
            "5. **Hết hạn xác nhận (15 phút) và hết hạn duyệt (24 giờ):** Kiểm tra thời hạn theo đồng hồ máy chủ UTC.",
            "6. **Từ chối đề nghị duyệt:** Người duyệt từ chối đề nghị hoàn tiền kèm lý do bắt buộc.",
            "7. **Lỗi thực thi và khôi phục:** Giả lập sự cố trong giao dịch hoàn tiền mô phỏng để chứng minh tính nguyên tố (ACID).",
            "",
            "Toàn bộ tình huống giả lập được ghi rõ nguồn gốc, mã đơn gốc (nếu biến đổi), phiên bản bộ sinh và giá trị khởi tạo ngẫu nhiên.",
        ]
    )

    doc_path.write_text("\n".join(lines), encoding="utf-8")


def main():
    print("Bắt đầu phân loại dữ liệu Olist theo luồng...")
    report = classify_flows(MANIFEST_PATH)

    REPORT_JSON.parent.mkdir(parents=True, exist_ok=True)
    with REPORT_JSON.open("w", encoding="utf-8") as f:
        json.dump(report, f, indent=2, ensure_ascii=False)
    print(f"Đã xuất báo cáo JSON: {REPORT_JSON}")

    write_documentation(report, DOC_MD)
    print(f"Đã cập nhật tài liệu: {DOC_MD}")


if __name__ == "__main__":
    main()
