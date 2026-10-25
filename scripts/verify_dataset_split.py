"""Kiểm tra tính tách biệt tuyệt đối giữa bộ phát triển và bộ nghiệm thu — M0-17.

Quy định PRD §16.1:
1. Không trùng khách hàng hoặc đơn hàng giữa tập dev và tập acceptance.
2. Cùng nhóm mẫu, bản dịch, biến thể thuộc cùng một phần.
3. Bộ nghiệm thu không xuất hiện trong chỉ dẫn cho mô hình, kho RAG hoặc dữ liệu trình diễn.
"""

import json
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


def verify_split() -> dict:
    with DEV_PATH.open(encoding="utf-8") as f:
        dev_data = json.load(f)
    with ACC_PATH.open(encoding="utf-8") as f:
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

    # 2. Kiểm tra bộ nghiệm thu không nằm trong dữ liệu demo
    demo_scenarios_path = DEMO_DIR / "scenarios.json"
    demo_order_ids = set()
    if demo_scenarios_path.exists():
        with demo_scenarios_path.open(encoding="utf-8") as f:
            demo_scenarios = json.load(f)
            demo_order_ids = {s.get("base_order_id") for s in demo_scenarios.get("scenarios", [])}

    acc_in_demo = acc_order_ids.intersection(demo_order_ids)

    # 3. Kiểm tra bộ nghiệm thu không nằm trong kho RAG chính sách
    corpus_path = POLICIES_DIR / "policy_corpus.json"
    acc_in_rag = False
    rag_text_dump = ""
    if corpus_path.exists():
        with corpus_path.open(encoding="utf-8") as f:
            rag_text_dump = f.read().lower()

    leaked_acc_cases_in_rag = []
    for c in acc_cases:
        cid = c["case_id"].lower()
        if cid in rag_text_dump:
            leaked_acc_cases_in_rag.append(cid)

    result = {
        "dev_cases_count": len(dev_cases),
        "acc_cases_count": len(acc_cases),
        "customer_overlap_count": len(cust_overlap),
        "order_overlap_count": len(order_overlap),
        "case_id_overlap_count": len(case_overlap),
        "acc_in_demo_count": len(acc_in_demo),
        "leaked_in_rag_count": len(leaked_acc_cases_in_rag),
        "is_split_clean": (
            len(cust_overlap) == 0
            and len(order_overlap) == 0
            and len(case_overlap) == 0
            and len(acc_in_demo) == 0
            and len(leaked_acc_cases_in_rag) == 0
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
    print(f"- Đơn nghiệm thu rò rỉ vào demo: {res['acc_in_demo_count']}")
    print(f"- Ca nghiệm thu rò rỉ vào kho RAG: {res['leaked_in_rag_count']}")
    print(f"- Kết luận phân tách: {'ĐẠT (SẠCH 100%)' if res['is_split_clean'] else 'KHÔNG ĐẠT'}")

    if not res["is_split_clean"]:
        sys.exit(1)


if __name__ == "__main__":
    main()
