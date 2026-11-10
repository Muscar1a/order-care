"""Đối chiếu tiền từng đơn Olist cho M0-05; không sửa dữ liệu nguồn."""

import csv
import json
import platform
import re
from collections import Counter
from decimal import Decimal, localcontext
from pathlib import Path

if __package__:
    from .olist_csv import verified_rows
else:
    from olist_csv import verified_rows


ROOT = Path(__file__).resolve().parents[1]
FILES = {
    "orders": "olist_orders_dataset.csv",
    "items": "olist_order_items_dataset.csv",
    "payments": "olist_order_payments_dataset.csv",
}
CSV_FIELDS = [
    "order_id",
    "order_status",
    "item_count",
    "payment_count",
    "price_centavos",
    "freight_centavos",
    "expected_centavos",
    "paid_centavos",
    "delta_centavos",
    "reconciliation",
    "payment_types",
    "zero_payment_rows",
    "invalid_installment_rows",
    "invalid_money_fields",
]


def to_centavos(value):
    text = value.strip()
    if not re.fullmatch(r"[+-]?[0-9]+(?:\.[0-9]{1,2})?", text):
        raise ValueError("Số tiền thiếu hoặc không đúng định dạng centavo")
    with localcontext() as context:
        context.prec = max(28, len(text) + 2)
        return int(Decimal(text) * 100)


def reconcile(orders, items, payments):
    records = {}
    for row in orders:
        order_id = row["order_id"]
        if not order_id.strip() or order_id in records:
            raise ValueError("Mã đơn thiếu hoặc trùng; cần kiểm tra lại khóa")
        records[order_id] = {
            "order_id": order_id,
            "order_status": row["order_status"],
            "item_count": 0,
            "payment_count": 0,
            "price_centavos": 0,
            "freight_centavos": 0,
            "paid_centavos": 0,
            "payment_types": set(),
            "zero_payment_rows": 0,
            "invalid_installment_rows": 0,
            "invalid_money_fields": set(),
        }
    if not records:
        raise ValueError("Danh sách đơn rỗng")
    amount_stats = {
        field: {
            "rows": 0,
            "valid_rows": 0,
            "zero_rows": 0,
            "invalid_rows": 0,
            "negative_rows": 0,
            "total_valid_centavos": 0,
            "examples": [],
        }
        for field in ("price", "freight_value", "payment_value")
    }
    methods = {}
    installments = Counter()
    source_counts = Counter()
    for source, rows, fields, line_key in (
        (
            "items",
            items,
            (("price", "price_centavos"), ("freight_value", "freight_centavos")),
            "order_item_id",
        ),
        (
            "payments",
            payments,
            (("payment_value", "paid_centavos"),),
            "payment_sequential",
        ),
    ):
        seen = set()
        for ordinal, row in enumerate(rows, start=1):
            order_id = row["order_id"]
            key = (order_id, row[line_key])
            if order_id not in records or not row[line_key].strip() or key in seen:
                raise ValueError(
                    f"Khóa hoặc quan hệ không hợp lệ: {source}, bản ghi {ordinal}"
                )
            seen.add(key)
            source_counts[source] += 1
            record = records[order_id]
            record["item_count" if source == "items" else "payment_count"] += 1
            for field, target in fields:
                stats = amount_stats[field]
                stats["rows"] += 1
                try:
                    amount = to_centavos(row[field])
                except ValueError:
                    reason = "invalid_format"
                else:
                    reason = "negative_amount" if amount < 0 else None
                if reason:
                    record["invalid_money_fields"].add(field)
                    stats["invalid_rows"] += 1
                    stats["negative_rows"] += reason == "negative_amount"
                    if len(stats["examples"]) < 5:
                        stats["examples"].append(
                            {
                                "order_id": order_id,
                                "record": ordinal,
                                "value": row[field],
                                "reason": reason,
                            }
                        )
                else:
                    record[target] += amount
                    stats["valid_rows"] += 1
                    stats["zero_rows"] += amount == 0
                    stats["total_valid_centavos"] += amount
                if source == "payments":
                    method = row["payment_type"]
                    record["payment_types"].add(method)
                    method_stats = methods.setdefault(
                        method,
                        {
                            "rows": 0,
                            "orders": set(),
                            "valid_centavos": 0,
                            "invalid_amount_rows": 0,
                            "zero_rows": 0,
                            "invalid_installment_rows": 0,
                        },
                    )
                    method_stats["rows"] += 1
                    method_stats["orders"].add(order_id)
                    method_stats["invalid_amount_rows"] += bool(reason)
                    if not reason:
                        method_stats["valid_centavos"] += amount
                        method_stats["zero_rows"] += amount == 0
                        record["zero_payment_rows"] += amount == 0
                    installment = row["payment_installments"]
                    installments[installment] += 1
                    invalid = (
                        not re.fullmatch(r"[0-9]+", installment) or int(installment) < 1
                    )
                    method_stats["invalid_installment_rows"] += bool(invalid)
                    record["invalid_installment_rows"] += bool(invalid)
    groups, by_state, deltas = Counter(), {}, Counter()
    comparable_expected = comparable_paid = 0
    output = []
    for _order_id, record in sorted(records.items()):
        invalid = record["invalid_money_fields"]
        if not record["item_count"] or "price" in invalid:
            record["price_centavos"] = None
        if not record["item_count"] or "freight_value" in invalid:
            record["freight_centavos"] = None
        record["expected_centavos"] = (
            record["price_centavos"] + record["freight_centavos"]
            if record["price_centavos"] is not None
            and record["freight_centavos"] is not None
            else None
        )
        if not record["payment_count"] or "payment_value" in invalid:
            record["paid_centavos"] = None
        expected, paid = record["expected_centavos"], record["paid_centavos"]
        record["delta_centavos"] = (
            paid - expected if expected is not None and paid is not None else None
        )
        if invalid:
            group = "invalid_amounts"
        elif not record["item_count"] and not record["payment_count"]:
            group = "missing_both"
        elif not record["item_count"]:
            group = "missing_items"
        elif not record["payment_count"]:
            group = "missing_payments"
        else:
            group = "matched" if record["delta_centavos"] == 0 else "mismatched"
            deltas[record["delta_centavos"]] += 1
            comparable_expected += expected
            comparable_paid += paid
        record["reconciliation"] = group
        record["payment_types"] = ";".join(sorted(record["payment_types"]))
        record["invalid_money_fields"] = ";".join(sorted(invalid))
        groups[group] += 1
        by_state.setdefault(group, Counter())[record["order_status"]] += 1
        output.append(record)
    for stats in methods.values():
        stats["orders"] = len(stats["orders"])
    mismatches = [row for row in output if row["reconciliation"] == "mismatched"]
    summary = {
        "scope": "M0-05",
        "python": platform.python_version(),
        "currency": "BRL",
        "unit": "centavo",
        "order_count": len(output),
        "source_rows": dict(source_counts),
        "groups": dict(sorted(groups.items())),
        "by_state": {
            group: dict(sorted(states.items()))
            for group, states in sorted(by_state.items())
        },
        "amount_fields": amount_stats,
        "payment_methods": dict(sorted(methods.items())),
        "installment_distribution": dict(sorted(installments.items())),
        "multiple_items_and_payments": sum(
            row["item_count"] > 1 and row["payment_count"] > 1 for row in output
        ),
        "multiple_payment_orders": sum(row["payment_count"] > 1 for row in output),
        "comparable_expected_centavos": comparable_expected,
        "comparable_paid_centavos": comparable_paid,
        "comparable_net_delta_centavos": comparable_paid - comparable_expected,
        "delta_distribution": {
            str(delta): count for delta, count in sorted(deltas.items())
        },
        "mismatch_buckets": {
            "one_centavo": sum(abs(row["delta_centavos"]) == 1 for row in mismatches),
            "two_to_one_hundred_centavos": sum(
                2 <= abs(row["delta_centavos"]) <= 100 for row in mismatches
            ),
            "over_one_hundred_centavos": sum(
                abs(row["delta_centavos"]) > 100 for row in mismatches
            ),
        },
        "largest_mismatches": sorted(
            mismatches, key=lambda row: (-abs(row["delta_centavos"]), row["order_id"])
        )[:10],
    }
    return summary, output


def brl(centavos):
    return (
        ("-" if centavos < 0 else "")
        + f"{abs(centavos) // 100:,}".replace(",", ".")
        + f",{abs(centavos) % 100:02}"
    )


def render_markdown(report):
    labels = {
        "matched": "Khớp chính xác",
        "mismatched": "Lệch tiền",
        "missing_items": "Thiếu dòng hàng",
        "missing_payments": "Thiếu thanh toán",
        "missing_both": "Thiếu cả hai bảng con",
        "invalid_amounts": "Tiền không hợp lệ",
    }
    lines = [
        "# Đối chiếu tiền Olist — M0-05",
        "",
        "Báo cáo do `scripts/reconcile_olist.py` tạo từ ba CSV gốc: đơn,",
        "dòng hàng và thành phần thanh toán. Không sửa dữ liệu hoặc làm tròn sai lệch.",
        "Nguồn và giấy phép: [bản kê Olist](../data/olist-manifest.json).",
        "",
        f"Môi trường: Python {report['python']}; chỉ dùng thư viện chuẩn.",
        "Chi tiết: [JSON tổng hợp](../data/reports/olist-money-summary.json) và",
        "[CSV từng đơn](../data/reports/olist-money-orders.csv).",
        "",
        "## 1. Quy tắc đối chiếu",
        "",
        "- Chuyển chuỗi tiền sang số nguyên centavo chính xác; 100 centavo = 1 BRL.",
        "- Cộng riêng `price` và `freight_value` theo đơn trong bảng dòng hàng.",
        "- Cộng riêng `payment_value` theo đơn trong bảng thanh toán.",
        "- Không nhân số tiền với `payment_installments`; không nối hai bảng con trước khi cộng.",
        "- Sai lệch = tổng thanh toán − tổng giá mặt hàng − tổng phí vận chuyển.",
        "- Mọi sai lệch khác 0 đều cần xem xét theo PRD; không có ngưỡng bỏ qua.",
        "- Thiếu bảng con hoặc tiền không hợp lệ tạo tổng chưa xác định, không thay bằng 0.",
        "",
        "CSV dùng đơn vị centavo. Ô tổng hoặc sai lệch rỗng có nghĩa chưa xác định.",
        "Mã đơn giữ kiểu chuỗi; các nhóm kết quả dùng mã ở cột `reconciliation`.",
        "",
        "## 2. Kết quả theo đơn",
        "",
        "| Nhóm | Mã trong CSV | Số đơn |",
        "| --- | --- | ---: |",
    ]
    for group, label in labels.items():
        lines.append(f"| {label} | `{group}` | {report['groups'].get(group, 0)} |")
    lines += [
        f"| Tổng | | {report['order_count']} |",
        "",
        "Các nhóm trên loại trừ nhau. Khớp tiền chỉ xác nhận số học; chưa xác nhận",
        "phương thức thanh toán, thời gian hoặc điều kiện hủy/hoàn tiền.",
        "",
        "### 2.1. Phân bố theo trạng thái nguồn",
        "",
        "| Nhóm | Trạng thái | Số đơn |",
        "| --- | --- | ---: |",
    ]
    for group, states in report["by_state"].items():
        for state, count in states.items():
            lines.append(f"| {labels[group]} | `{state}` | {count} |")
    lines += [
        "",
        "## 3. Mức sai lệch",
        "",
        "| Độ lớn sai lệch | Số đơn |",
        "| --- | ---: |",
        f"| 1 centavo | {report['mismatch_buckets']['one_centavo']} |",
        f"| 2–100 centavo | {report['mismatch_buckets']['two_to_one_hundred_centavos']} |",
        f"| Trên 100 centavo | {report['mismatch_buckets']['over_one_hundred_centavos']} |",
        "",
        "Tổng trên nhóm có đủ hai bảng con và tiền hợp lệ:",
        "",
        "| Chỉ số | BRL |",
        "| --- | ---: |",
        f"| Giá mặt hàng cộng phí | {brl(report['comparable_expected_centavos'])} |",
        f"| Thanh toán | {brl(report['comparable_paid_centavos'])} |",
        f"| Sai lệch ròng | {brl(report['comparable_net_delta_centavos'])} |",
        "",
        "Sai lệch ròng không thay cho kiểm tra từng đơn; chênh lệch trái dấu có thể bù nhau.",
        "",
        "### 3.1. Mười sai lệch lớn nhất",
        "",
        "| Mã đơn | Trạng thái | Mặt hàng và phí (BRL) | Thanh toán (BRL) | Lệch (BRL) |",
        "| --- | --- | ---: | ---: | ---: |",
    ]
    for row in report["largest_mismatches"]:
        lines.append(
            f"| `{row['order_id']}` | `{row['order_status']}` | {brl(row['expected_centavos'])} | {brl(row['paid_centavos'])} | {brl(row['delta_centavos'])} |"
        )
    lines += [
        "",
        "## 4. Trường tiền và thanh toán",
        "",
        "| Trường | Số dòng | Dòng bằng 0 | Dòng âm | Dòng không hợp lệ | Tổng tiền hợp lệ (BRL) |",
        "| --- | ---: | ---: | ---: | ---: | ---: |",
    ]
    for field, stats in report["amount_fields"].items():
        lines.append(
            f"| `{field}` | {stats['rows']} | {stats['zero_rows']} | {stats['negative_rows']} | {stats['invalid_rows']} | {brl(stats['total_valid_centavos'])} |"
        )
    lines += [
        "",
        "Số âm nằm trong số không hợp lệ. Tổng chỉ gồm các giá trị hợp lệ;",
        "không coi tổng từng phần là tổng đầy đủ nếu có giá trị không hợp lệ.",
        "",
        "| Phương thức nguồn | Số dòng | Số đơn | Tiền hợp lệ (BRL) | Dòng bằng 0 | Số kỳ thiếu, sai định dạng hoặc dưới 1 |",
        "| --- | ---: | ---: | ---: | ---: | ---: |",
    ]
    for method, stats in report["payment_methods"].items():
        lines.append(
            f"| `{method}` | {stats['rows']} | {stats['orders']} | {brl(stats['valid_centavos'])} | {stats['zero_rows']} | {stats['invalid_installment_rows']} |"
        )
    lines += [
        "",
        "Một đơn có thể dùng nhiều phương thức; không cộng cột số đơn để tính khách hoặc đơn duy nhất.",
        f"Có {report['multiple_payment_orders']} đơn có nhiều thành phần thanh toán;",
        f"{report['multiple_items_and_payments']} đơn có đồng thời nhiều dòng hàng và nhiều thành phần thanh toán.",
        "",
        "Giá trị bằng 0 hoặc số kỳ dưới 1 được ghi riêng. Báo cáo không tự suy ra",
        "khách chưa trả tiền hoặc phương thức đủ điều kiện hoàn. Nguyên nhân lệch",
        "chưa được xác nhận; không gán chênh lệch cho lãi, giảm giá hay lỗi làm tròn.",
        "",
        "## 5. Chạy lại và giới hạn",
        "",
        "Chạy từ thư mục dự án:",
        "",
        "```powershell",
        "python -m pytest -q",
        "python scripts/reconcile_olist.py",
        "```",
        "",
        "Tập lệnh kiểm tra nội dung, tiêu đề và số dòng với bản kê trước khi xuất",
        "kết quả. Dòng con trùng khóa hoặc không thuộc đơn nào làm lệnh dừng rõ lỗi.",
        "Báo cáo M0-06 kiểm tra thời gian; M0-07 phân loại ứng viên theo luồng.",
        "Báo cáo này chưa thực hiện nhập dữ liệu, sửa số tiền hoặc giao dịch hoàn tiền.",
        "",
    ]
    return "\n".join(lines)


def main():
    data_dir = ROOT / "data"
    manifest = json.loads(
        (data_dir / "olist-manifest.json").read_text(encoding="utf-8")
    )
    entries = {Path(entry["path"]).name: entry for entry in manifest["files"]}
    sources = {
        name: verified_rows(data_dir, entries[filename])
        for name, filename in FILES.items()
    }
    summary, orders = reconcile(
        sources["orders"], sources["items"], sources["payments"]
    )
    summary["source_files"] = [entries[filename] for filename in FILES.values()]
    output_dir = data_dir / "reports"
    output_dir.mkdir(parents=True, exist_ok=True)
    with (output_dir / "olist-money-orders.csv").open(
        "w", encoding="utf-8", newline=""
    ) as stream:
        writer = csv.DictWriter(stream, fieldnames=CSV_FIELDS)
        writer.writeheader()
        writer.writerows(orders)
    (output_dir / "olist-money-summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    (ROOT / "docs/data-money.md").write_text(render_markdown(summary), encoding="utf-8")
    print(
        "docs/data-money.md\ndata/reports/olist-money-summary.json\ndata/reports/olist-money-orders.csv"
    )


if __name__ == "__main__":
    main()
