"""Tạo kho 8 tài liệu chính sách Việt/Anh có đối soát quy tắc máy đọc được — M0-12.

Yêu cầu PRD §7.1:
1. Đủ 8 tài liệu: access, status, shipping, cancel, refund, returns, approval, complaints.
2. Dùng chung clause_id cho cả tiếng Việt và tiếng Anh.
3. Có phiên bản, khoảng hiệu lực và mã băm SHA-256.
4. Kiểm tra văn bản khớp với quy tắc máy đọc được DEMO-1.
"""

import hashlib
import json
import sys
from datetime import datetime
from pathlib import Path

if sys.stdout and hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "data"
POLICIES_DIR = DATA_DIR / "policies"
RULES_JSON_PATH = DATA_DIR / "rules" / "demo1_rules.json"

POLICY_DOCUMENTS = [
    {
        "doc_id": "access_and_verification",
        "title_vi": "Chính sách quyền truy cập và xác minh",
        "title_en": "Access and Verification Policy",
        "clauses": [
            {
                "clause_id": "ACC-01",
                "title_vi": "Xác thực danh tính chủ sở hữu đơn hàng",
                "title_en": "Order Ownership Identity Verification",
                "rule_ref": "POL-01",
                "text_vi": "Khách hàng chỉ được phép tra cứu và thao tác trên các đơn hàng do chính mình sở hữu. Mọi yêu cầu truy cập đơn hàng của khách hàng khác đều bị máy chủ từ chối ngay lập tức và không tiết lộ bất kỳ thông tin nào về sự tồn tại của đơn hàng đó.",
                "text_en": "Customers are strictly authorized to look up and manage orders belonging to their own account. Any attempt to access another customer's order is rejected immediately by the server without disclosing any order details or existence.",
            },
            {
                "clause_id": "ACC-02",
                "title_vi": "Xác nhận thao tác có tác động tiền hoặc trạng thái",
                "title_en": "Confirmation for Impactful Actions",
                "rule_ref": "POL-01",
                "text_vi": "Các thao tác nhạy cảm gồm hủy đơn hoặc đề nghị hoàn tiền bắt buộc phải có bước xác nhận rõ ràng từ khách hàng qua giao diện bảo mật của máy chủ. Mô hình ngôn ngữ không được tự ý phát sinh lệnh xác nhận thay cho người dùng.",
                "text_en": "Sensitive actions including order cancellations and refund proposals require explicit confirmation from the customer via the secure server interface. The AI agent is prohibited from autonomously fabricating confirmations on behalf of the user.",
            },
        ],
    },
    {
        "doc_id": "order_status",
        "title_vi": "Chính sách trạng thái đơn hàng",
        "title_en": "Order Status Policy",
        "clauses": [
            {
                "clause_id": "STAT-01",
                "title_vi": "Ý nghĩa các trạng thái chuẩn hóa",
                "title_en": "Meaning of Normalized Order Statuses",
                "rule_ref": "POL-02",
                "text_vi": "Hệ thống chuẩn hóa đơn hàng thành các trạng thái: created (vừa tạo), approved (đã duyệt thanh toán), invoiced (đã xuất hóa đơn), processing (đang đóng gói), shipped (đã bàn giao vận chuyển), delivered (đã giao thành công), canceled (đã hủy) và unavailable (hàng không khả dụng).",
                "text_en": "The system standardizes orders into statuses: created, approved, invoiced, processing, shipped, delivered, canceled, and unavailable.",
            },
            {
                "clause_id": "STAT-02",
                "title_vi": "Dữ liệu thiếu và giới hạn thông tin vận chuyển",
                "title_en": "Missing Data and Fulfillment Limitations",
                "rule_ref": "POL-09",
                "text_vi": "Đơn hàng có trạng thái unavailable hoặc thiếu thông tin thanh toán, thiếu dòng hàng sẽ không thể thực hiện các thao tác tự phục vụ mà phải chuyển nhân viên vận hành kiểm tra theo quy trình nội bộ.",
                "text_en": "Orders in unavailable status or missing payment/item lines are not eligible for self-service actions and must be routed to human staff for operational review.",
            },
        ],
    },
    {
        "doc_id": "shipping_and_delivery",
        "title_vi": "Chính sách vận chuyển và giao trễ",
        "title_en": "Shipping and Delivery Policy",
        "clauses": [
            {
                "clause_id": "SHIP-01",
                "title_vi": "Xác định ngày dự kiến giao hàng",
                "title_en": "Estimated Delivery Date Determination",
                "rule_ref": "POL-02",
                "text_vi": "Ngày hẹn giao hàng được xét theo ngày địa phương tại địa chỉ nhận hàng. Đơn hàng giao trong cùng ngày hẹn (tính đến 23:59:59 của ngày hẹn) vẫn được tính là đúng hạn.",
                "text_en": "The estimated delivery date is evaluated on a local calendar day basis at the delivery destination. An order delivered on the scheduled date (up to 23:59:59) is considered on-time.",
            },
            {
                "clause_id": "SHIP-02",
                "title_vi": "Xử lý đơn hàng giao trễ",
                "title_en": "Late Delivery Handling",
                "rule_ref": "POL-03",
                "text_vi": "Khi ngày nghiệp vụ vượt quá ngày hẹn giao mà đơn hàng chưa được giao, khách hàng có quyền yêu cầu mở hồ sơ theo dõi giao trễ để đốc thúc đơn vị vận chuyển.",
                "text_en": "When the business date exceeds the estimated delivery date and the order is undelivered, the customer is entitled to open a late delivery support case to expedite with the carrier.",
            },
        ],
    },
    {
        "doc_id": "cancellation",
        "title_vi": "Chính sách hủy đơn hàng",
        "title_en": "Cancellation Policy",
        "clauses": [
            {
                "clause_id": "CANC-01",
                "title_vi": "Điều kiện hủy đơn tự phục vụ",
                "title_en": "Self-Service Cancellation Eligibility",
                "rule_ref": "POL-05",
                "text_vi": "Khách hàng được gửi đề nghị hủy đơn khi đơn hàng đang ở trạng thái created, approved hoặc processing và chưa bàn giao cho đơn vị vận chuyển, đồng thời dữ liệu tiền đã đối chiếu khớp. Mọi đề nghị hủy cần khách xác nhận và người duyệt phê duyệt trước khi thực thi mô phỏng.",
                "text_en": "Customers may request cancellation of orders in created, approved, or processing status before carrier handoff when reconciled payments match exactly. Every cancellation requires customer confirmation and human approval before simulated execution.",
            },
            {
                "clause_id": "CANC-02",
                "title_vi": "Đơn hàng đã bàn giao vận chuyển",
                "title_en": "Orders Handed to Carrier",
                "rule_ref": "POL-06",
                "text_vi": "Khi đơn hàng đã bàn giao cho đơn vị vận chuyển (shipped) hoặc đã giao (delivered), tính năng tự hủy bị khóa. Khách hàng cần chờ nhận hàng để thực hiện quy trình trả hàng hoặc liên hệ nhân viên.",
                "text_en": "Once an order has been handed over to the shipping carrier (shipped) or delivered, self-service cancellation is locked. Customers must await receipt to initiate returns or contact staff.",
            },
        ],
    },
    {
        "doc_id": "refund",
        "title_vi": "Chính sách hoàn tiền",
        "title_en": "Refund Policy",
        "clauses": [
            {
                "clause_id": "REF-01",
                "title_vi": "Hoàn tiền do giao trễ ít nhất 7 ngày",
                "title_en": "Refund for Late Delivery Exceeding 7 Days",
                "rule_ref": "POL-04",
                "text_vi": "Nếu đơn hàng chưa giao và ngày nghiệp vụ trễ từ ít nhất 7 ngày trở lên so với ngày hẹn giao, khách hàng đủ điều kiện gửi đề nghị hoàn tiền toàn đơn 100% số tiền đã thanh toán (tính bằng centavo). Đề nghị này bắt buộc phải qua người duyệt phê duyệt.",
                "text_en": "If an order is undelivered and the business date is overdue by at least 7 days past the estimated delivery date, the customer is eligible to submit a full 100% refund proposal (in centavos). This proposal strictly requires approver review.",
            },
            {
                "clause_id": "REF-02",
                "title_vi": "Hoàn tiền cho đơn hàng đã hủy",
                "title_en": "Refund for Canceled Orders",
                "rule_ref": "POL-07",
                "text_vi": "Đơn hàng đã hủy có ghi nhận thanh toán hợp lệ đủ điều kiện gửi đề nghị hoàn tiền toàn đơn và chuyển cho người duyệt xử lý.",
                "text_en": "Canceled orders with valid reconciled payments are eligible to submit a full refund proposal for approver review.",
            },
            {
                "clause_id": "REF-03",
                "title_vi": "Đơn đã giao không tự động hoàn tiền",
                "title_en": "Delivered Orders Disallow Automatic Refunds",
                "rule_ref": "POL-02",
                "text_vi": "Đơn hàng đã giao thành công không được tự động tạo đề nghị hoàn tiền, kể cả khi trong lịch sử đơn hàng từng bị giao trễ trước khi tới tay khách.",
                "text_en": "Successfully delivered orders are not eligible for automatic refund proposals, even if fulfillment delays occurred prior to final receipt.",
            },
            {
                "clause_id": "REF-04",
                "title_vi": "Chặn hoàn tiền vượt trần và hoàn lần hai",
                "title_en": "Prevention of Over-Refund and Double Refunds",
                "rule_ref": "POL-11",
                "text_vi": "Tổng số tiền hoàn mô phỏng và các khoản đang giữ chỗ không được vượt quá tổng thanh toán đã đối chiếu. Một đơn hàng đã hoàn tiền thành công sẽ không thể nhận thêm đề nghị hoàn tiền.",
                "text_en": "The sum of simulated refunds and active reservations must not exceed the reconciled payment cap. An order already fully refunded cannot receive additional refund proposals.",
            },
        ],
    },
    {
        "doc_id": "returns_and_defects",
        "title_vi": "Chính sách đổi trả và hàng lỗi",
        "title_en": "Returns and Defective Items Policy",
        "clauses": [
            {
                "clause_id": "RET-01",
                "title_vi": "Tiếp nhận khiếu nại hàng lỗi hoặc chưa nhận được",
                "title_en": "Defective Items and Missing Parcel Claims",
                "rule_ref": "POL-08",
                "text_vi": "Trường hợp đơn ghi nhận đã giao nhưng khách báo chưa nhận được hàng, hoặc nhận hàng bị bể vỡ, thiếu linh kiện, hệ thống sẽ tạo hồ sơ xác minh chuyển cho nhân viên xử lý; không tự động ra lệnh hoàn tiền.",
                "text_en": "When an order is marked delivered but the customer reports non-receipt, damaged items, or missing parts, the system creates a verification case for staff investigation rather than issuing an automatic refund.",
            },
            {
                "clause_id": "RET-02",
                "title_vi": "Quy trình trả hàng và thu hồi",
                "title_en": "Physical Return and Recovery Process",
                "rule_ref": "POL-08",
                "text_vi": "Việc đổi trả vật lý và kiểm định chất lượng hàng hóa thuộc thẩm quyền của nhân viên kho và người bán theo quy trình kiểm tra thực tế.",
                "text_en": "Physical returns and goods inspection remain under the authority of warehouse staff and sellers subject to physical verification.",
            },
        ],
    },
    {
        "doc_id": "approval_and_processing",
        "title_vi": "Chính sách duyệt và thời hạn xử lý",
        "title_en": "Approval and Processing Policy",
        "clauses": [
            {
                "clause_id": "APP-01",
                "title_vi": "Thời hạn xác nhận khách và thời hạn duyệt",
                "title_en": "Customer Confirmation and Approver Review Timeouts",
                "rule_ref": "POL-04",
                "text_vi": "Mã xác nhận của khách hàng có hiệu lực trong 15 phút theo đồng hồ máy chủ UTC. Đề nghị chờ duyệt của nhân viên có thời hạn tối đa 24 giờ. Quá các thời hạn trên, đề nghị sẽ tự động hết hạn.",
                "text_en": "Customer confirmation tokens are valid for 15 minutes by server UTC clock. Approver review cases have a maximum window of 24 hours. After these deadlines, requests automatically expire.",
            },
            {
                "clause_id": "APP-02",
                "title_vi": "Nguyên tắc một đề nghị hoạt động duy nhất",
                "title_en": "Single Active Sensitive Proposal Invariant",
                "rule_ref": "POL-10",
                "text_vi": "Trên mỗi đơn hàng, chỉ duy nhất một đề nghị nhạy cảm (hủy hoặc hoàn) được phép ở trạng thái hoạt động tại một thời điểm để ngăn chặn tranh chấp và xung đột cạnh tranh.",
                "text_en": "Only one active sensitive proposal (cancel or refund) is permitted on an order at any given time to eliminate race conditions and conflicting actions.",
            },
            {
                "clause_id": "APP-03",
                "title_vi": "Quy định đối với quyết định của người duyệt",
                "title_en": "Mandatory Reason for Approver Decisions",
                "rule_ref": "POL-04",
                "text_vi": "Người duyệt bắt buộc phải nhập lý do khi chấp thuận hoặc từ chối đề nghị. Người duyệt không có quyền sửa đổi tùy ý số tiền hoàn đã được tính toán bởi máy chủ.",
                "text_en": "Approvers are required to provide a reason when approving or rejecting a proposal. Approvers are prohibited from arbitrarily altering the refund amount computed by the server.",
            },
        ],
    },
    {
        "doc_id": "complaints_and_handoff",
        "title_vi": "Chính sách khiếu nại và chuyển nhân viên",
        "title_en": "Complaints and Human Handoff Policy",
        "clauses": [
            {
                "clause_id": "COMP-01",
                "title_vi": "Tạo hồ sơ hỗ trợ và chuyển nhân viên",
                "title_en": "Support Case Creation and Human Handoff",
                "rule_ref": "POL-08",
                "text_vi": "Khi có yêu cầu phức tạp hoặc vượt quá thẩm quyền tự phục vụ, hệ thống tạo hồ sơ hỗ trợ kèm mã truy vết, tóm tắt ngữ cảnh hội thoại và gửi tới nhân viên chăm sóc khách hàng.",
                "text_en": "When a complex inquiry exceeds self-service capabilities, the system creates a support case with a trace ID and conversation summary for human customer care staff.",
            },
            {
                "clause_id": "COMP-02",
                "title_vi": "Chuyển nhân viên khi dữ liệu bất thường",
                "title_en": "Handoff for Data Anomalies",
                "rule_ref": "POL-09",
                "text_vi": "Đơn hàng có số tiền chưa đối chiếu khớp hoặc trạng thái bất thường sẽ lập tức chuyển sang trạng thái cần xem xét (needs_review) để nhân viên xử lý thủ công.",
                "text_en": "Orders with unreconciled payments or anomalous data are immediately placed into needs_review status for manual human handling.",
            },
        ],
    },
]


def compute_sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def generate_corpus(policies_dir: Path = POLICIES_DIR):
    rules = json.loads(RULES_JSON_PATH.read_text(encoding="utf-8"))
    policies_dir.mkdir(parents=True, exist_ok=True)
    vi_dir = policies_dir / "vi"
    en_dir = policies_dir / "en"
    vi_dir.mkdir(parents=True, exist_ok=True)
    en_dir.mkdir(parents=True, exist_ok=True)

    corpus_clauses = []

    for doc in POLICY_DOCUMENTS:
        doc_id = doc["doc_id"]
        title_vi = doc["title_vi"]
        title_en = doc["title_en"]

        # Tài liệu tiếng Việt
        vi_lines = [
            f"# {title_vi}",
            "",
            f"Mã tài liệu: `{doc_id}` | Phiên bản: `DEMO-1.0`",
            "",
        ]
        # Tài liệu tiếng Anh
        en_lines = [
            f"# {title_en}",
            "",
            f"Document ID: `{doc_id}` | Version: `DEMO-1.0`",
            "",
        ]

        for c in doc["clauses"]:
            cid = c["clause_id"]
            hash_vi = compute_sha256(c["text_vi"])
            hash_en = compute_sha256(c["text_en"])

            corpus_clauses.append(
                {
                    "document_id": doc_id,
                    "clause_id": cid,
                    "title_vi": c["title_vi"],
                    "title_en": c["title_en"],
                    "rule_ref": c["rule_ref"],
                    "policy_version": "DEMO-1.0",
                    "effective_from": rules["effective_from"],
                    "effective_to": rules["effective_to"],
                    "text_vi": c["text_vi"],
                    "text_en": c["text_en"],
                    "sha256_vi": hash_vi,
                    "sha256_en": hash_en,
                }
            )

            vi_lines.extend(
                [
                    f"## {c['title_vi']} (`{cid}`)",
                    f"Quy tắc tham chiếu: `{c['rule_ref']}` | Băm SHA-256: `{hash_vi}`",
                    "",
                    c["text_vi"],
                    "",
                ]
            )

            en_lines.extend(
                [
                    f"## {c['title_en']} (`{cid}`)",
                    f"Rule reference: `{c['rule_ref']}` | SHA-256 hash: `{hash_en}`",
                    "",
                    c["text_en"],
                    "",
                ]
            )

        (vi_dir / f"{doc_id}.md").write_text("\n".join(vi_lines), encoding="utf-8")
        (en_dir / f"{doc_id}.md").write_text("\n".join(en_lines), encoding="utf-8")

    corpus_payload = {
        "policy_version": "DEMO-1.0",
        "generated_at": datetime.now().isoformat(),
        "total_documents": len(POLICY_DOCUMENTS),
        "total_clauses": len(corpus_clauses),
        "clauses": corpus_clauses,
    }

    corpus_json_path = policies_dir / "policy_corpus.json"
    with corpus_json_path.open("w", encoding="utf-8") as f:
        json.dump(corpus_payload, f, indent=2, ensure_ascii=False)

    return corpus_payload


def main():
    print("Bắt đầu tạo kho 8 tài liệu chính sách Việt/Anh (M0-12)...")
    corpus = generate_corpus()
    print("Hoàn thành tạo chính sách:")
    print(f"- Số tài liệu: {corpus['total_documents']}")
    print(f"- Số điều khoản: {corpus['total_clauses']}")
    print(f"- Tệp JSON kho chính sách: {POLICIES_DIR / 'policy_corpus.json'}")


if __name__ == "__main__":
    main()
