"""Khảo sát khóa, quan hệ và trường thiếu của Olist cho M0-04."""

import csv
import hashlib
import json
import platform
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TABLES = {
    "customers": "olist_customers_dataset.csv",
    "geolocation": "olist_geolocation_dataset.csv",
    "items": "olist_order_items_dataset.csv",
    "payments": "olist_order_payments_dataset.csv",
    "reviews": "olist_order_reviews_dataset.csv",
    "orders": "olist_orders_dataset.csv",
    "products": "olist_products_dataset.csv",
    "sellers": "olist_sellers_dataset.csv",
    "categories": "product_category_name_translation.csv",
}
KEYS = {
    "customers": [("customer_id",), ("customer_unique_id",)],
    "geolocation": [("geolocation_zip_code_prefix",)],
    "items": [("order_id", "order_item_id")],
    "payments": [("order_id", "payment_sequential")],
    "reviews": [("review_id",), ("review_id", "order_id"), ("order_id",)],
    "orders": [("order_id",), ("customer_id",)],
    "products": [("product_id",)],
    "sellers": [("seller_id",)],
    "categories": [("product_category_name",)],
}
RELATIONS = [
    ("orders", "customer_id", "customers", "customer_id", True),
    ("items", "order_id", "orders", "order_id", True),
    ("items", "product_id", "products", "product_id", True),
    ("items", "seller_id", "sellers", "seller_id", True),
    ("payments", "order_id", "orders", "order_id", True),
    ("reviews", "order_id", "orders", "order_id", True),
    ("products", "product_category_name", "categories", "product_category_name", True),
    (
        "customers",
        "customer_zip_code_prefix",
        "geolocation",
        "geolocation_zip_code_prefix",
        False,
    ),
    (
        "sellers",
        "seller_zip_code_prefix",
        "geolocation",
        "geolocation_zip_code_prefix",
        False,
    ),
]


def missing(value):
    return not value.strip()


def key_summary(counts, missing_rows):
    duplicates = {key: count for key, count in counts.items() if count > 1}
    return {
        "distinct_complete_keys": len(counts),
        "missing_rows": missing_rows,
        "duplicate_groups": len(duplicates),
        "rows_in_duplicate_groups": sum(duplicates.values()),
        "excess_rows": sum(count - 1 for count in duplicates.values()),
        "examples": [
            {"key": list(key), "rows": duplicates[key]}
            for key in sorted(duplicates)[:5]
        ],
    }


def profile_table(path, columns, keys, tracked_columns):
    counts = {key: Counter() for key in keys}
    absent_keys = Counter()
    absent = Counter()
    values = {column: Counter() for column in tracked_columns}
    order_states = {}
    states = Counter()
    missing_by_state = {}
    row_count = 0
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.reader(stream, strict=True)
        header = next(reader, None)
        if header != columns or len(set(columns)) != len(columns):
            raise ValueError(f"Tiêu đề không khớp bản kê: {path.name}")
        for row_count, cells in enumerate(reader, start=1):
            if len(cells) != len(columns):
                raise ValueError(f"Sai số cột: {path.name}, bản ghi {row_count}")
            row = dict(zip(columns, cells))
            for column, value in row.items():
                absent[column] += missing(value)
            for key in keys:
                parts = tuple(row[column] for column in key)
                if any(missing(part) for part in parts):
                    absent_keys[key] += 1
                else:
                    counts[key][parts] += 1
            for column in tracked_columns:
                values[column][row[column]] += 1
            if "order_status" in row:
                state = row["order_status"]
                states[state] += 1
                order_states.setdefault(row["order_id"], state)
                state_missing = missing_by_state.setdefault(state, Counter())
                for column, value in row.items():
                    state_missing[column] += missing(value)
    if not row_count:
        raise ValueError(f"Bảng rỗng: {path.name}")
    result = {
        "rows": row_count,
        "missing": {
            column: {
                "rows": absent[column],
                "percent": round(100 * absent[column] / row_count, 6),
            }
            for column in columns
        },
        "keys": [
            {"columns": list(key), **key_summary(counts[key], absent_keys[key])}
            for key in keys
        ],
    }
    if states:
        result["states"] = dict(sorted(states.items()))
        result["missing_by_state"] = {
            state: dict(sorted(columns.items()))
            for state, columns in sorted(missing_by_state.items())
        }
    return result, values, order_states


def relation_summary(child, parent):
    parent_keys = {key for key in parent if not missing(key)}
    child_keys = {key for key in child if not missing(key)}
    orphaned = sorted(child_keys - parent_keys)
    unreferenced = sorted(parent_keys - child_keys)
    return {
        "missing_child_rows": sum(
            count for key, count in child.items() if missing(key)
        ),
        "orphan_rows": sum(child[key] for key in orphaned),
        "orphan_distinct_values": len(orphaned),
        "orphan_examples": orphaned[:5],
        "unreferenced_parent_values": len(unreferenced),
        "unreferenced_parent_rows": sum(parent[key] for key in unreferenced),
        "unreferenced_parent_examples": unreferenced[:5],
        "repeated_parent_values": sum(parent[key] > 1 for key in parent_keys),
    }


def build_profile(data_dir):
    manifest = json.loads(
        (data_dir / "olist-manifest.json").read_text(encoding="utf-8")
    )
    files = {Path(entry["path"]).name: entry for entry in manifest["files"]}
    tables, values, states = {}, {}, {}
    for name, filename in TABLES.items():
        entry = files[filename]
        path = data_dir / entry["path"]
        tracked = set()
        for child, column, parent, parent_column, _ in RELATIONS:
            if child == name:
                tracked.add(column)
            if parent == name:
                tracked.add(parent_column)
        if name == "customers":
            tracked.add("customer_unique_id")
        keys = list(KEYS[name])
        if name == "geolocation":
            keys.append(tuple(entry["columns"]))
        with path.open("rb") as stream:
            digest = hashlib.file_digest(stream, "sha256").hexdigest()
        if digest != entry["sha256"]:
            raise ValueError(f"Nội dung nguồn khác bản kê: {filename}")
        result, values[name], order_states = profile_table(
            path, entry["columns"], keys, sorted(tracked)
        )
        if result["rows"] != entry["rows_excluding_header"]:
            raise ValueError(f"Số dòng khác bản kê: {filename}")
        with path.open("rb") as stream:
            if hashlib.file_digest(stream, "sha256").hexdigest() != digest:
                raise ValueError(f"Dữ liệu đổi trong lúc khảo sát: {filename}")
        tables[name] = {"file": filename, "sha256": digest, **result}
        if name == "orders":
            states = order_states
    relations = []
    for child, column, parent, parent_column, required in RELATIONS:
        relations.append(
            {
                "child": f"{child}.{column}",
                "parent": f"{parent}.{parent_column}",
                "business_relation": required,
                **relation_summary(
                    values[child][column], values[parent][parent_column]
                ),
            }
        )
    coverage = {}
    for name in ("items", "payments", "reviews"):
        uncovered = sorted(
            set(values["orders"]["order_id"]) - set(values[name]["order_id"])
        )
        coverage[name] = {
            "orders_without_rows": len(uncovered),
            "by_state": dict(
                sorted(Counter(states[order_id] for order_id in uncovered).items())
            ),
            "examples": uncovered[:5],
        }
    buyers = values["customers"]["customer_unique_id"]
    return {
        "scope": "M0-04",
        "python": platform.python_version(),
        "source_downloaded_at_utc": manifest["downloaded_at_utc"],
        "tables": tables,
        "relations": relations,
        "order_coverage": coverage,
        "customers": {
            "distinct_customer_ids": len(values["customers"]["customer_id"]),
            "distinct_customer_unique_ids": len(buyers),
            "unique_ids_with_multiple_rows": sum(
                count > 1 for count in buyers.values()
            ),
            "maximum_rows_per_unique_id": max(buyers.values()),
            "rows_per_unique_id_distribution": dict(
                sorted(Counter(buyers.values()).items())
            ),
        },
    }


def render_markdown(report):
    tables = report["tables"]
    lines = [
        "# Khảo sát dữ liệu Olist — M0-04",
        "",
        "Báo cáo được tạo bởi `scripts/profile_olist.py` từ chín CSV gốc.",
        "Phạm vi gồm khóa, quan hệ, trường thiếu và phân bố trạng thái.",
        "Chưa đối chiếu tiền, thứ tự thời gian hoặc điều kiện nghiệp vụ.",
        "",
        f"Môi trường chạy: Python {report['python']}; chỉ dùng thư viện chuẩn.",
        "Nguồn: [bản kê Olist](../data/olist-manifest.json).",
        "Kết quả có cấu trúc: [tệp JSON](../data/reports/olist-profile.json).",
        "",
        "## 1. Cách kiểm tra",
        "",
        "- Đọc toàn bộ bản ghi bằng bộ đọc CSV; không đếm dòng văn bản.",
        "- Giữ ID và mã vùng dưới dạng chuỗi, gồm số 0 đầu.",
        "- Ô rỗng hoặc chỉ có khoảng trắng được tính là thiếu; không sửa giá trị.",
        "- Khóa có thành phần thiếu được đếm riêng, không gộp vào khóa trùng.",
        "- Dòng dư do trùng bằng tổng số dòng của nhóm trùng trừ số nhóm.",
        "- Quan hệ được đếm theo dòng con và giá trị khác nhau ở cả hai chiều.",
        "- Đối chiếu nội dung nguồn với bản kê trước và sau khi đọc từng CSV.",
        "",
        "## 2. Số dòng và khóa",
        "",
        "`customer_id` là khóa của bản ghi khách gắn với đơn.",
        "`customer_unique_id` nhóm các lần mua của cùng khách; lặp là hợp lệ.",
        "`review_id`, cặp đánh giá/đơn và mã đơn trong bảng đánh giá là khóa ứng viên.",
        "Mã vùng địa lý không được giả định là khóa duy nhất. Kiểm tra toàn dòng",
        "địa lý chỉ phát hiện bản ghi giống hệt; không xác định điểm địa lý duy nhất.",
        "",
        "| Bảng | Số dòng | Trường kiểm tra | Giá trị đủ khác nhau | Dòng thiếu khóa | Nhóm trùng | Dòng trong nhóm trùng | Dòng dư |",
        "| --- | ---: | --- | ---: | ---: | ---: | ---: | ---: |",
    ]
    for name, table in tables.items():
        for key in table["keys"]:
            columns = ", ".join(f"`{column}`" for column in key["columns"])
            lines.append(
                f"| `{name}` | {table['rows']} | {columns} | {key['distinct_complete_keys']} | {key['missing_rows']} | {key['duplicate_groups']} | {key['rows_in_duplicate_groups']} | {key['excess_rows']} |"
            )
    lines += [
        "",
        "## 3. Quan hệ",
        "",
        "Bảy quan hệ đầu phục vụ nghiệp vụ. Hai quan hệ mã vùng cuối chỉ",
        "kiểm tra độ phủ tham khảo; geolocation nằm ngoài bản đầu.",
        "Giá trị con rỗng được đếm riêng với giá trị không tìm thấy ở bảng cha.",
        "",
        "| Trường con → trường cha | Dòng con thiếu giá trị | Dòng con không có cha | Giá trị con không có cha | Giá trị cha chưa được tham chiếu | Giá trị cha lặp |",
        "| --- | ---: | ---: | ---: | ---: | ---: |",
    ]
    for relation in report["relations"]:
        lines.append(
            f"| `{relation['child']}` → `{relation['parent']}` | {relation['missing_child_rows']} | {relation['orphan_rows']} | {relation['orphan_distinct_values']} | {relation['unreferenced_parent_values']} | {relation['repeated_parent_values']} |"
        )
    lines += [
        "",
        "### 3.1. Đơn thiếu bản ghi liên quan",
        "",
        "Thiếu dòng thanh toán không chứng minh khách chưa trả tiền.",
        "",
        "| Bảng con | Số đơn không có dòng con | Phân bố trạng thái nguồn |",
        "| --- | ---: | --- |",
    ]
    for name, coverage in report["order_coverage"].items():
        distribution = "; ".join(
            f"`{state}`: {count}" for state, count in coverage["by_state"].items()
        )
        lines.append(
            f"| `{name}` | {coverage['orders_without_rows']} | {distribution or 'Không có'} |"
        )
    lines += ["", "## 4. Khách hàng", "", "| Chỉ số | Giá trị |", "| --- | ---: |"]
    for label, key in [
        ("Mã customer_id khác nhau", "distinct_customer_ids"),
        ("Mã customer_unique_id khác nhau", "distinct_customer_unique_ids"),
        ("Mã khách có nhiều bản ghi", "unique_ids_with_multiple_rows"),
        ("Số bản ghi lớn nhất cho một mã khách", "maximum_rows_per_unique_id"),
    ]:
        lines.append(f"| {label} | {report['customers'][key]} |")
    lines += [
        "",
        "## 5. Phân bố trạng thái đơn",
        "",
        "Giữ nguyên nhãn nguồn; ánh xạ trạng thái nghiệp vụ thuộc M0-07.",
        "",
        "| Trạng thái | Số đơn | Tỷ lệ (%) |",
        "| --- | ---: | ---: |",
    ]
    for state, count in tables["orders"]["states"].items():
        lines.append(
            f"| `{state}` | {count} | {100 * count / tables['orders']['rows']:.6f} |"
        )
    lines += [
        "",
        "## 6. Trường thiếu",
        "",
        "Tỷ lệ tính trên toàn bộ số dòng của từng bảng; gồm cả cột không thiếu.",
        "",
        "| Bảng | Cột | Số dòng thiếu | Tỷ lệ (%) |",
        "| --- | --- | ---: | ---: |",
    ]
    for name, table in tables.items():
        for column, stats in table["missing"].items():
            lines.append(
                f"| `{name}` | `{column}` | {stats['rows']} | {stats['percent']:.6f} |"
            )
    category_relation = next(
        item
        for item in report["relations"]
        if item["child"] == "products.product_category_name"
    )
    review_key = tables["reviews"]["keys"][0]
    lines += [
        "",
        "## 7. Điều cần lưu ý cho bước nhập",
        "",
        f"- Có {report['order_coverage']['items']['orders_without_rows']} đơn thiếu dòng hàng và {report['order_coverage']['payments']['orders_without_rows']} đơn thiếu dòng thanh toán.",
        f"- Có {category_relation['missing_child_rows']} sản phẩm thiếu loại và {category_relation['orphan_rows']} sản phẩm có loại không tìm thấy trong bảng dịch.",
        "- Loại thiếu bản dịch: "
        + ", ".join(f"`{value}`" for value in category_relation["orphan_examples"])
        + ".",
        f"- `review_id` có {review_key['duplicate_groups']} nhóm lặp; không dùng riêng trường này làm khóa duy nhất.",
        "- Mã vùng có nhiều dòng địa lý. Nối trực tiếp có thể nhân số dòng;",
        "  không suy ra một vị trí duy nhất từ mã vùng.",
        "- Thiếu trường hoặc quan hệ cần quy tắc xử lý ở M0-07 và M0-08;",
        "  báo cáo hiện tại không tự sửa hoặc loại dòng.",
        "",
        "## 8. Kiểm tra lại",
        "",
        "Chạy từ thư mục dự án:",
        "",
        "```powershell",
        "python -m unittest discover -s tests -v",
        "python scripts/profile_olist.py",
        "```",
        "",
        "JSON lưu tối đa năm ví dụ cho mỗi nhóm khóa trùng hoặc quan hệ thiếu,",
        "phân bố số bản ghi theo mã khách và trường thiếu theo trạng thái đơn.",
        "Báo cáo không sửa, loại bỏ hoặc cách ly dòng nguồn. Kết quả này chưa",
        "xác nhận dữ liệu đủ điều kiện nhập hoặc tự động hoàn tiền.",
        "",
    ]
    return "\n".join(lines)


def main():
    report = build_profile(ROOT / "data")
    output = ROOT / "data/reports/olist-profile.json"
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    (ROOT / "docs/data-profile.md").write_text(
        render_markdown(report), encoding="utf-8"
    )
    print("docs/data-profile.md\ndata/reports/olist-profile.json")


if __name__ == "__main__":
    main()
