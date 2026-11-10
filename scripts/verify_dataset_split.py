"""Kiểm tra tính tách biệt tuyệt đối giữa bộ phát triển và bộ nghiệm thu — M0-17.

Quy định PRD §16.1:
1. Không trùng khách hàng hoặc đơn hàng giữa tập dev và tập acceptance.
2. Cùng nhóm mẫu, bản dịch, biến thể thuộc cùng một phần.
3. Bộ nghiệm thu không xuất hiện trong chỉ dẫn cho mô hình, kho RAG hoặc dữ liệu trình diễn.
"""

import json
import re
import sys
from pathlib import Path

if sys.stdout and hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

ROOT = Path(__file__).resolve().parents[1]
EVAL_DIR = ROOT / "data" / "eval"
DEV_PATH = EVAL_DIR / "dev_cases.json"
ACC_PATH = EVAL_DIR / "acceptance_cases.json"
POLICIES_DIR = ROOT / "data" / "policies"
DEMO_DIR = ROOT / "data" / "demo"


def verify_split(
    dev_path: Path = DEV_PATH,
    acc_path: Path = ACC_PATH,
    demo_dir: Path = DEMO_DIR,
    policies_dir: Path = POLICIES_DIR,
) -> dict:
    with dev_path.open(encoding="utf-8") as f:
        dev_data = json.load(f)
    with acc_path.open(encoding="utf-8") as f:
        acc_data = json.load(f)

    dev_cases = dev_data["cases"]
    acc_cases = acc_data["cases"]

    # 1. Tập hợp các ID
    dev_cust_ids = {c.get("customer_id") for c in dev_cases if c.get("customer_id")}
    acc_cust_ids = {c.get("customer_id") for c in acc_cases if c.get("customer_id")}

    dev_order_ids = {c.get("order_id") for c in dev_cases if c.get("order_id")}
    acc_order_ids = {c.get("order_id") for c in acc_cases if c.get("order_id")}

    dev_case_ids = {c.get("case_id") for c in dev_cases}
    acc_case_ids = {c.get("case_id") for c in acc_cases}

    cust_overlap = dev_cust_ids.intersection(acc_cust_ids)
    order_overlap = dev_order_ids.intersection(acc_order_ids)
    case_overlap = dev_case_ids.intersection(acc_case_ids)
    group_overlap = {}
    for key in ("template_group_id", "scenario_group_id"):
        group_overlap[key] = {c[key] for c in dev_cases} & {c[key] for c in acc_cases}

    def prompts(cases):
        return {
            re.sub(
                r"\b(?:dev|acceptance)_ord_\d+(?:_2)?\b|\d+",
                "<value>",
                t["message"].lower(),
            )
            for c in cases
            for t in c["user_turns"]
        }

    prompt_overlap = prompts(dev_cases) & prompts(acc_cases)

    # Kiểm tra cả ID và câu nguyên văn, kể cả câu chính sách không chứa mã đơn.
    def values(data):
        if isinstance(data, dict):
            return "\n".join(values(v) for v in data.values())
        if isinstance(data, list):
            return "\n".join(values(v) for v in data)
        return data if isinstance(data, str) else ""

    def content(path):
        raw = path.read_text(encoding="utf-8")
        return values(json.loads(raw)) if path.suffix == ".json" else raw

    demo_text = "\n".join(content(p) for p in demo_dir.rglob("*.json")).lower()
    rag_text_dump = "\n".join(
        content(p)
        for p in policies_dir.rglob("*")
        if p.is_file() and p.suffix in {".json", ".md"}
    ).lower()
    leaked_acc_cases_in_rag = []
    leaked_acc_cases_in_demo = []
    for c in acc_cases:
        markers = [
            c["case_id"],
            c["order_id"],
            c["customer_id"],
            *(t["message"] for t in c["user_turns"]),
        ]
        if any(marker.lower() in rag_text_dump for marker in markers):
            leaked_acc_cases_in_rag.append(c["case_id"])
        if any(marker.lower() in demo_text for marker in markers):
            leaked_acc_cases_in_demo.append(c["case_id"])

    result = {
        "dev_cases_count": len(dev_cases),
        "acc_cases_count": len(acc_cases),
        "customer_overlap_count": len(cust_overlap),
        "order_overlap_count": len(order_overlap),
        "case_id_overlap_count": len(case_overlap),
        "template_group_overlap_count": len(group_overlap["template_group_id"]),
        "scenario_group_overlap_count": len(group_overlap["scenario_group_id"]),
        "prompt_overlap_count": len(prompt_overlap),
        "acc_in_demo_count": len(leaked_acc_cases_in_demo),
        "leaked_in_rag_count": len(leaked_acc_cases_in_rag),
        "is_split_clean": (
            len(dev_cases) >= 100
            and len(acc_cases) == 200
            and len(cust_overlap) == 0
            and len(order_overlap) == 0
            and len(case_overlap) == 0
            and not leaked_acc_cases_in_demo
            and len(leaked_acc_cases_in_rag) == 0
            and not any(group_overlap.values())
            and not prompt_overlap
        ),
    }

    return result


def main():
    print("Kiểm tra phân tách dữ liệu phát triển và nghiệm thu (M0-17)...")
    res = verify_split()
    print("Kết quả kiểm tra phân tách:")
    print(f"- Số ca phát triển: {res['dev_cases_count']}")
    print(f"- Số ca nghiệm thu: {res['acc_cases_count']}")
    print(f"- Trùng lặp khách hàng: {res['customer_overlap_count']}")
    print(f"- Trùng lặp đơn hàng: {res['order_overlap_count']}")
    print(f"- Trùng lặp mã ca: {res['case_id_overlap_count']}")
    print(f"- Ca nghiệm thu rò rỉ vào demo: {res['acc_in_demo_count']}")
    print(f"- Nhóm mẫu trùng: {res['template_group_overlap_count']}")
    print(f"- Nhóm tình huống trùng: {res['scenario_group_overlap_count']}")
    print(f"- Câu trùng sau chuẩn hóa: {res['prompt_overlap_count']}")
    print(f"- Ca nghiệm thu rò rỉ vào kho RAG: {res['leaked_in_rag_count']}")
    print(
        f"- Kết luận phân tách: {'ĐẠT (SẠCH 100%)' if res['is_split_clean'] else 'KHÔNG ĐẠT'}"
    )

    if not res["is_split_clean"]:
        sys.exit(1)


if __name__ == "__main__":
    main()
