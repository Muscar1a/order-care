"""Khảo sát thời gian nguồn Olist cho M0-06; không suy ra trạng thái quá khứ."""

import csv
import json
import platform
import re
from collections import Counter
from datetime import datetime
from pathlib import Path

if __package__:
    from .olist_csv import verified_rows
else:
    from olist_csv import verified_rows


ROOT = Path(__file__).resolve().parents[1]
FILES = {
    "orders": "olist_orders_dataset.csv",
    "items": "olist_order_items_dataset.csv",
    "reviews": "olist_order_reviews_dataset.csv",
}
ORDER_FIELDS = [
    "order_purchase_timestamp",
    "order_approved_at",
    "order_delivered_carrier_date",
    "order_delivered_customer_date",
    "order_estimated_delivery_date",
]
TIME_FIELDS = {
    "orders": ORDER_FIELDS,
    "items": ["shipping_limit_date"],
    "reviews": ["review_creation_date", "review_answer_timestamp"],
}
ORDER_RULES = [
    ("approved_before_purchase", ORDER_FIELDS[0], ORDER_FIELDS[1], False),
    ("carrier_before_purchase", ORDER_FIELDS[0], ORDER_FIELDS[2], False),
    ("delivered_before_purchase", ORDER_FIELDS[0], ORDER_FIELDS[3], False),
    ("carrier_before_approved", ORDER_FIELDS[1], ORDER_FIELDS[2], False),
    ("delivered_before_approved", ORDER_FIELDS[1], ORDER_FIELDS[3], False),
    ("delivered_before_carrier", ORDER_FIELDS[2], ORDER_FIELDS[3], False),
    ("estimated_date_before_purchase_date", ORDER_FIELDS[0], ORDER_FIELDS[4], True),
]
ISSUE_FIELDS = [
    "source",
    "record",
    "order_id",
    "record_key",
    "order_status",
    "issue",
    "first_field",
    "first_value",
    "second_field",
    "second_value",
]
TIME_ASSUMPTION = {
    "timezone": "America/Sao_Paulo",
    "verified": False,
    "scope": "Các cột thời gian trong CSV Olist",
    "basis": "Giả định tại PRD mục 6.4; nguồn không ghi độ lệch UTC",
    "converted_to_utc": False,
    "original_values_preserved": True,
}


def parse_timestamp(value):
    if not value.strip():
        return None
    if not re.fullmatch(
        r"[0-9]{4}-[0-9]{2}-[0-9]{2} [0-9]{2}:[0-9]{2}:[0-9]{2}", value
    ):
        raise ValueError("Thời gian không đúng định dạng nguồn YYYY-MM-DD HH:MM:SS")
    return datetime.fromisoformat(value)


def delivery_timing(delivered, estimated):
    if delivered is None or estimated is None:
        return "unknown", None
    days = (delivered.date() - estimated.date()).days
    return ("late" if days > 0 else "early" if days < 0 else "on_time"), days


def audit_times(orders, items, reviews):
    fields = {
        f"{source}.{field}": {
            "rows": 0,
            "valid": 0,
            "missing": 0,
            "invalid": 0,
            "minimum": None,
            "maximum": None,
            "missing_by_state": Counter(),
        }
        for source, columns in TIME_FIELDS.items()
        for field in columns
    }
    issues, parents, source_rows, comparisons = [], {}, Counter(), Counter()
    timing = Counter({group: 0 for group in ("early", "on_time", "late", "unknown")})
    timing_by_state, late_days = {}, Counter()
    late_order_examples, largest_shipping_gaps = [], []

    def issue(source, ordinal, row, key, code, first, second="", first_value=None):
        issues.append(
            {
                "source": source,
                "record": ordinal,
                "order_id": row["order_id"],
                "record_key": key,
                "order_status": parents[row["order_id"]]["raw"]["order_status"],
                "issue": code,
                "first_field": first,
                "first_value": row.get(first, "")
                if first_value is None
                else first_value,
                "second_field": second,
                "second_value": row.get(second, ""),
            }
        )

    def parsed_row(source, ordinal, row, key):
        dates = {}
        state = parents[row["order_id"]]["raw"]["order_status"]
        for field in TIME_FIELDS[source]:
            stats = fields[f"{source}.{field}"]
            stats["rows"] += 1
            try:
                dates[field] = parse_timestamp(row[field])
            except ValueError:
                dates[field] = None
                stats["invalid"] += 1
                issue(source, ordinal, row, key, f"invalid_{field}", field)
            else:
                if dates[field] is None:
                    stats["missing"] += 1
                    stats["missing_by_state"][state] += 1
                else:
                    stats["valid"] += 1
                    value = row[field]
                    stats["minimum"] = (
                        min(stats["minimum"], value) if stats["minimum"] else value
                    )
                    stats["maximum"] = (
                        max(stats["maximum"], value) if stats["maximum"] else value
                    )
        return dates

    for ordinal, row in enumerate(orders, start=1):
        order_id = row["order_id"]
        if not order_id.strip() or order_id in parents:
            raise ValueError("Mã đơn thiếu hoặc trùng; cần kiểm tra lại khóa")
        parents[order_id] = {"raw": row}
        dates = parsed_row("orders", ordinal, row, order_id)
        parents[order_id]["dates"] = dates
        source_rows["orders"] += 1
        for code, first, second, date_only in ORDER_RULES:
            start, end = dates[first], dates[second]
            if start is not None and end is not None:
                comparisons[code] += 1
                reversed_pair = end.date() < start.date() if date_only else end < start
                if reversed_pair:
                    issue("orders", ordinal, row, order_id, code, first, second)
        required = (
            ORDER_FIELDS
            if row["order_status"] == "delivered"
            else [ORDER_FIELDS[0], ORDER_FIELDS[4]]
        )
        for field in required:
            if not row[field].strip():
                issue(
                    "orders", ordinal, row, order_id, f"missing_required_{field}", field
                )
        if row["order_status"] != "delivered" and dates[ORDER_FIELDS[3]] is not None:
            issue(
                "orders",
                ordinal,
                row,
                order_id,
                "non_delivered_with_delivery_timestamp",
                ORDER_FIELDS[3],
            )
        group, days = delivery_timing(dates[ORDER_FIELDS[3]], dates[ORDER_FIELDS[4]])
        timing[group] += 1
        timing_by_state.setdefault(row["order_status"], Counter())[group] += 1
        if group == "late":
            late_days[days] += 1
            if len(late_order_examples) < 5:
                late_order_examples.append(
                    {
                        "order_id": order_id,
                        "order_status": row["order_status"],
                        "delivered": row[ORDER_FIELDS[3]],
                        "estimated": row[ORDER_FIELDS[4]],
                        "late_calendar_days": days,
                    }
                )
    if not parents:
        raise ValueError("Danh sách đơn rỗng")
    for source, rows, key_field in (
        ("items", items, "order_item_id"),
        ("reviews", reviews, "review_id"),
    ):
        seen = set()
        for ordinal, row in enumerate(rows, start=1):
            order_id = row["order_id"]
            key = f"{order_id}/{row[key_field]}"
            if order_id not in parents or not row[key_field].strip() or key in seen:
                raise ValueError(
                    f"Khóa hoặc quan hệ không hợp lệ: {source}, bản ghi {ordinal}"
                )
            seen.add(key)
            source_rows[source] += 1
            dates = parsed_row(source, ordinal, row, key)
            parent = parents[order_id]
            if (
                source == "items"
                and dates["shipping_limit_date"] is not None
                and parent["dates"][ORDER_FIELDS[0]] is not None
            ):
                largest_shipping_gaps.append(
                    {
                        "order_id": order_id,
                        "record_key": key,
                        "purchase": parent["raw"][ORDER_FIELDS[0]],
                        "shipping_limit": row["shipping_limit_date"],
                        "calendar_days": (
                            dates["shipping_limit_date"].date()
                            - parent["dates"][ORDER_FIELDS[0]].date()
                        ).days,
                    }
                )
                largest_shipping_gaps.sort(
                    key=lambda entry: (-entry["calendar_days"], entry["record_key"])
                )
                del largest_shipping_gaps[5:]
            rules = (
                [
                    (
                        "shipping_limit_before_purchase",
                        "order_purchase_timestamp",
                        "shipping_limit_date",
                    ),
                    (
                        "shipping_limit_before_approved",
                        "order_approved_at",
                        "shipping_limit_date",
                    ),
                ]
                if source == "items"
                else [
                    (
                        "review_creation_before_purchase",
                        "order_purchase_timestamp",
                        "review_creation_date",
                    ),
                    (
                        "review_answer_before_creation",
                        "review_creation_date",
                        "review_answer_timestamp",
                    ),
                ]
            )
            for code, first, second in rules:
                start = dates[first] if first in dates else parent["dates"][first]
                end = dates[second]
                if start is not None and end is not None:
                    comparisons[code] += 1
                    if end < start:
                        issue(
                            source,
                            ordinal,
                            row,
                            key,
                            code,
                            first,
                            second,
                            row[first] if first in row else parent["raw"][first],
                        )
    issue_counts = Counter(row["issue"] for row in issues)
    return {
        "scope": "M0-06",
        "python": platform.python_version(),
        "time_assumption": TIME_ASSUMPTION,
        "source_rows": dict(source_rows),
        "fields": fields,
        "comparisons": dict(sorted(comparisons.items())),
        "issue_counts": dict(sorted(issue_counts.items())),
        "issue_rows": len(issues),
        "orders_with_issues": len({row["order_id"] for row in issues}),
        "orders_with_order_timestamp_issues": len(
            {row["order_id"] for row in issues if row["source"] == "orders"}
        ),
        "issue_order_counts": {
            code: len({row["order_id"] for row in issues if row["issue"] == code})
            for code in sorted(issue_counts)
        },
        "delivery_timing": dict(timing),
        "delivery_timing_by_state": {
            state: dict(counts) for state, counts in sorted(timing_by_state.items())
        },
        "late_days_distribution": {
            str(day): count for day, count in sorted(late_days.items())
        },
        "late_at_least_seven_days": sum(
            count for day, count in late_days.items() if day >= 7
        ),
        "late_order_examples": late_order_examples,
        "largest_shipping_gaps": largest_shipping_gaps,
    }, issues


def render_markdown(report):
    lines = [
        "# Khảo sát thời gian Olist — M0-06",
        "",
        "Báo cáo do `scripts/audit_olist_time.py` tạo từ CSV đơn, dòng hàng và đánh giá.",
        "Nguồn: [bản kê Olist](../data/olist-manifest.json).",
        "Chi tiết: [JSON tổng hợp](../data/reports/olist-time-summary.json) và",
        "[CSV các điểm cần xem xét](../data/reports/olist-time-issues.csv).",
        "",
        f"Môi trường: Python {report['python']}; chỉ dùng thư viện chuẩn.",
        "",
        "## 1. Giả định và phạm vi",
        "",
        "- Nguồn ghi `YYYY-MM-DD HH:MM:SS`, không ghi độ lệch UTC.",
        "- Giả định `America/Sao_Paulo` theo PRD; múi giờ nguồn chưa được xác nhận.",
        "- Giữ nguyên chuỗi nguồn; không gán độ lệch cố định hoặc chuyển sang UTC.",
        "- Thứ tự mốc so theo giờ ghi ở nguồn; kết quả là điểm cần xem xét.",
        "- Ngày hẹn xét theo ngày địa phương: giao trong cùng ngày hẹn vẫn đúng hẹn.",
        "- Không dùng đồng hồ máy chủ để xét đơn lịch sử chưa giao là trễ.",
        "- Không suy ra trạng thái quá khứ hoặc quyền hoàn tiền từ giao trễ đã xảy ra.",
        "",
        "Các mốc bằng nhau không bị tính là đảo thứ tự. Nếu một mốc thiếu hoặc sai",
        "định dạng, cặp đó không được so; không thay giá trị thiếu bằng ngày khác.",
        "",
        "## 2. Trường thời gian",
        "",
        "| Bảng.cột | Số dòng | Hợp lệ | Thiếu | Không đọc được | Sớm nhất | Muộn nhất |",
        "| --- | ---: | ---: | ---: | ---: | --- | --- |",
    ]
    for field, stats in report["fields"].items():
        lines.append(
            f"| `{field}` | {stats['rows']} | {stats['valid']} | {stats['missing']} | {stats['invalid']} | {stats['minimum'] or 'Không có'} | {stats['maximum'] or 'Không có'} |"
        )
    lines += [
        "",
        "## 3. Thứ tự mốc và nhãn trạng thái",
        "",
        "| Mã kiểm tra cặp mốc | Số dòng đủ hai mốc hợp lệ | Số dòng đảo thứ tự |",
        "| --- | ---: | ---: |",
    ]
    for code, count in report["comparisons"].items():
        lines.append(f"| `{code}` | {count} | {report['issue_counts'].get(code, 0)} |")
    lines += [
        "",
        "Mã chứa `before` có nghĩa mốc đứng trước trong tên xuất hiện sớm hơn",
        "mốc đứng sau. Ví dụ `carrier_before_approved` là bàn giao trước duyệt.",
        "Hai mã `shipping_limit` và các mã `review` đếm dòng con, không phải đơn duy nhất.",
        "",
        "### 3.1. Trường bắt buộc thiếu hoặc nhãn khác mốc giao",
        "",
        "| Mã | Số dòng | Số đơn khác nhau |",
        "| --- | ---: | ---: |",
    ]
    for code, count in report["issue_counts"].items():
        if code not in report["comparisons"]:
            lines.append(
                f"| `{code}` | {count} | {report['issue_order_counts'][code]} |"
            )
    lines += [
        "",
        f"Có {report['orders_with_order_timestamp_issues']} đơn có điểm cần xem xét trong bảng đơn;",
        f"{report['orders_with_issues']} đơn nếu tính cả dòng hàng và đánh giá.",
        f"CSV có {report['issue_rows']} dòng nhận xét; một đơn có thể xuất hiện nhiều lần.",
        "",
        "Các đơn mang nhãn `delivered` được kiểm tra đủ năm mốc đơn. Các nhãn",
        "khác chỉ yêu cầu ngày mua và ngày hẹn tại bước khảo sát này. Thiếu mốc",
        "duyệt hoặc giao ở đơn chưa hoàn tất được thống kê, không tự kết luận lỗi.",
        "Mốc giao hiện có với nhãn khác `delivered` được giữ cùng nhãn nguồn.",
        "Chưa xác nhận nguyên nhân bất nhất; không sửa nhãn hay ngày theo suy đoán.",
        "",
        "## 4. Giao sớm, đúng ngày và trễ theo mốc nguồn",
        "",
        "| Nhóm | Số bản ghi đơn |",
        "| --- | ---: |",
    ]
    for group, label in [
        ("early", "Sớm hơn ngày hẹn"),
        ("on_time", "Trong ngày hẹn"),
        ("late", "Sau ngày hẹn"),
        ("unknown", "Thiếu hoặc sai mốc để so"),
    ]:
        lines.append(f"| {label} | {report['delivery_timing'][group]} |")
    lines += [
        "",
        "### 4.1. Phân bố theo nhãn trạng thái cuối",
        "",
        "| Nhãn nguồn | Sớm | Đúng ngày | Trễ | Chưa đủ mốc |",
        "| --- | ---: | ---: | ---: | ---: |",
    ]
    for state, counts in report["delivery_timing_by_state"].items():
        lines.append(
            f"| `{state}` | {counts.get('early', 0)} | {counts.get('on_time', 0)} | {counts.get('late', 0)} | {counts.get('unknown', 0)} |"
        )
    lines += [
        "",
        f"Có {report['late_at_least_seven_days']} bản ghi giao ít nhất bảy ngày sau ngày hẹn.",
        "Độ trễ là chênh lệch ngày giao và ngày hẹn, không phải số khoảng 24 giờ.",
        "Nhóm này có thể đồng thời có mốc khác cần xem xét. Nó không phải nhóm",
        "đang chờ giao hoặc đủ điều kiện hoàn tiền theo POL-04.",
        "",
        "## 5. Các hạn bàn giao xa ngày mua nhất",
        "",
        "| Mã bản ghi dòng hàng | Ngày mua nguồn | Hạn bàn giao nguồn | Chênh lệch ngày |",
        "| --- | --- | --- | ---: |",
    ]
    for entry in report["largest_shipping_gaps"]:
        lines.append(
            f"| `{entry['record_key']}` | {entry['purchase']} | {entry['shipping_limit']} | {entry['calendar_days']} |"
        )
    lines += [
        "",
        "Đây là các giá trị lớn nhất quan sát được, không phải kết luận về lỗi.",
        "Chưa có quy tắc thời hạn bàn giao để tự sửa hoặc loại các bản ghi này.",
        "",
        "## 6. Chạy lại và giới hạn",
        "",
        "Chạy từ thư mục dự án:",
        "",
        "```powershell",
        "python -m pytest -q",
        "python scripts/audit_olist_time.py",
        "```",
        "",
        "CSV giữ mã bản ghi, thứ tự bản ghi dữ liệu từ 1, mã đơn, nhãn nguồn và",
        "hai giá trị nguồn được so. JSON giữ số dòng thiếu theo nhãn và số ngày trễ.",
        "Các giá trị `minimum` và `maximum` chỉ tính trên mốc đọc được.",
        "Báo cáo M0-07 phân loại ứng viên theo trạng thái và số học tiền.",
        "Các kiểm tra thời gian ở đây vẫn áp dụng trước khi chọn dữ liệu.",
        "Báo cáo này không cách ly, nhập hoặc sửa dòng nguồn.",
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
    summary, issues = audit_times(
        sources["orders"], sources["items"], sources["reviews"]
    )
    summary["source_files"] = [entries[filename] for filename in FILES.values()]
    output = data_dir / "reports"
    output.mkdir(parents=True, exist_ok=True)
    with (output / "olist-time-issues.csv").open(
        "w", encoding="utf-8", newline=""
    ) as stream:
        writer = csv.DictWriter(stream, fieldnames=ISSUE_FIELDS)
        writer.writeheader()
        writer.writerows(issues)
    (output / "olist-time-summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    (ROOT / "docs/data-time.md").write_text(render_markdown(summary), encoding="utf-8")
    print(
        "docs/data-time.md\ndata/reports/olist-time-summary.json\ndata/reports/olist-time-issues.csv"
    )


if __name__ == "__main__":
    main()
