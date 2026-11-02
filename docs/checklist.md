# Danh sách kiểm tra dự án Order Care

Ngày cập nhật: 26/10/2026, múi giờ Asia/Bangkok. Phạm vi: bản trình diễn nghiên
cứu phi thương mại theo [tài liệu yêu cầu sản phẩm](prd.md). Các thuật ngữ và
chữ viết tắt được giải thích tại mục 1.2 của tài liệu đó. Nguồn dữ liệu theo
[nghiên cứu dữ liệu](data/data-research.md).

`☑` = có bằng chứng hoàn thành. `☐` = chưa hoàn thành hoặc chưa đủ bằng chứng.
Chỉ đổi sang `☑` khi có tệp, kiểm thử hoặc kết quả quan sát phù hợp. Một tài
liệu đề xuất đã có không có nghĩa các yêu cầu trong đó đã được triển khai hoặc
được nghiệm thu.

Các mục trong phần 1–6 thuộc bản đầu. Các mục trong phần 7 là tùy chọn hoặc
ngoài bản đầu. Không ấn định lịch khi chưa xác định nguồn lực. Kiểm thử đi cùng
từng phần triển khai; phần nghiệm thu kiểm tra toàn bộ.

## 1. Chuẩn bị dự án

| Mã | Xong | Công việc | Bằng chứng hoàn thành |
| --- | --- | --- | --- |
| S-01 | ☑ | Có bản mô tả dự án xác định mục tiêu và đầu ra | [Bản mô tả dự án](brief.md) |
| S-02 | ☑ | Có tài liệu yêu cầu sản phẩm đề xuất với phạm vi, luồng, quyền và tiêu chí nghiệm thu | [Tài liệu yêu cầu sản phẩm](prd.md), phiên bản 1.0 |
| S-03 | ☑ | Có nghiên cứu nguồn dữ liệu và giới hạn sử dụng | [Nghiên cứu dữ liệu](data/data-research.md) |
| S-04 | ☑ | Xác định nguồn lực, ngân sách mô hình và nơi chạy trình diễn | [Quyết định nguồn lực và chi phí](technical-design.md): một người, triển khai trên máy chủ, ưu tiên Gemma miễn phí; ngân sách mô hình dưới 3 USD, ngưỡng ứng dụng 2,50 USD; ghi rõ phần chưa biết về hạ tầng và tài khoản |
| S-05 | ☑ | Chọn công nghệ và thiết kế kỹ thuật tối thiểu | [Thiết kế kỹ thuật](technical-design.md): FastAPI, Pydantic, SQLAlchemy và Alembic, PostgreSQL và pgvector, Jinja2, phiên phía máy chủ, Gemma 4, phương án OpenAI, kiểm thử, giao dịch và khôi phục; một dịch vụ nghiệp vụ, hai tiến trình cùng mã |

## 2. M0 — Dữ liệu, chính sách và bộ tình huống

Tham chiếu: tài liệu yêu cầu sản phẩm §6–8, §16.1–16.2 và nghiên cứu dữ liệu
§7–8. M0 chuẩn bị dữ liệu, quy tắc và đặc tả ca kiểm thử. Các mục dưới đây
hoàn thành ở mức này. Bộ ca ghi đầu vào và kết quả mong đợi; bộ chạy và
nghiệm thu hành vi thuộc M1–M4. API hội thoại, phiên xác thực và tra cứu đơn
đã có ở M1-01–M1-04. Luồng duyệt, bộ thực thi, tác tử và giao diện còn
thuộc các mục sau. Đã hoàn thành toàn bộ M0, M1, M2-01, M2-02 và M2-03. Việc tiếp theo là M2-04.

| Mã | Xong | Công việc | Bằng chứng hoàn thành |
| --- | --- | --- | --- |
| M0-01 | ☑ | Tải và giải nén Olist từ nguồn chính thức | [Thư mục dữ liệu](../data/raw/olist/); đủ 9 CSV, gồm 99.441 đơn; dữ liệu gốc không đổi |
| M0-02 | ☑ | Lưu nguồn, phiên bản thông tin mô tả, giấy phép, kích thước và SHA-256 | [Bản kê](../data/olist-manifest.json), thông tin mô tả và văn bản giấy phép trong thư mục dữ liệu |
| M0-03 | ☑ | Kiểm tra toàn vẹn tệp nén và cấu trúc CSV | Tệp nén qua kiểm tra CRC; đủ tệp; đọc được CSV; số cột nhất quán; kích thước khớp thông tin mô tả; mã kiểm tra toàn vẹn hiện tại khớp bản kê |
| M0-04 | ☑ | Kiểm tra khóa, quan hệ, trường thiếu và phân bố trạng thái | [Báo cáo đủ 9 CSV](data/data-profile.md), [kết quả JSON](../data/reports/olist-profile.json), [tập lệnh tái lập](../scripts/profile_olist.py); kiểm thử đạt; truy vấn SQL độc lập khớp số liệu; phân biệt `customer_id` với `customer_unique_id`; giữ nguyên dữ liệu gốc |
| M0-05 | ☑ | Đối chiếu tiền | [Báo cáo tiền](data/data-money.md), [CSV đủ 99.441 đơn](../data/reports/olist-money-orders.csv), [JSON tổng hợp](../data/reports/olist-money-summary.json), [tập lệnh](../scripts/reconcile_olist.py); 98.089 đơn khớp, 576 lệch, 775 thiếu dòng hàng, 1 thiếu thanh toán; kiểm thử và SQL độc lập đạt; không nhân tiền theo số kỳ |
| M0-06 | ☑ | Kiểm tra mốc thời gian | [Báo cáo thời gian](data/data-time.md), [JSON](../data/reports/olist-time-summary.json), [CSV điểm cần xem xét](../data/reports/olist-time-issues.csv), [tập lệnh](../scripts/audit_olist_time.py); kiểm tra 8 trường và 11 cặp mốc; kiểm thử và SQL độc lập đạt; giả định múi giờ ghi trong bản kê; giữ nguyên thời gian nguồn |
| M0-07 | ☑ | Xác định dữ liệu dùng được cho từng luồng | [Báo cáo phân loại luồng](data/data-flows.md), [JSON tổng hợp](../data/reports/olist-flow-coverage.json), [tập lệnh](../scripts/classify_olist_flows.py); kiểm thử đạt [test_classify_olist_flows.py](../tests/test_classify_olist_flows.py); công bố ánh xạ 8 trạng thái nguồn; 303 đơn hủy tự phục vụ, 459 đơn hoàn tiền, 1.358 đơn cần xem xét |
| M0-08 | ☑ | Xây lệnh nhập dữ liệu có kiểm tra và cách ly lỗi — FR-21 | [Báo cáo nhập](../data/reports/ingest-summary.json), [CSV cách ly](../data/quarantine/quarantined_records.csv), [CSDL gốc](../data/processed/base_dataset.db), [tập lệnh](../scripts/ingest_dataset.py); [kiểm thử](../tests/test_ingest.py); 550.759 dòng vào = 548.509 chấp nhận + 2.250 cách ly, gồm 623 sản phẩm và 1.627 dòng hàng liên quan; khóa ngoại hợp lệ; nhập lỗi giữ bản cũ; SHA-256 nguồn không đổi |
| M0-09 | ☑ | Tách dữ liệu gốc, dữ liệu vận hành và bản tình huống | [Mô hình tách 3 tầng](../order_care/core/data_layer.py), [tập lệnh đặt lại](../scripts/reset_demo.py), [CSDL trình diễn](../data/processed/order_care_demo.db); kiểm thử đạt [test_data_separation.py](../tests/test_data_separation.py); đặt lại không sửa Olist; lưu rõ nguồn gốc trường biến đổi |
| M0-10 | ☑ | Tách ngày nghiệp vụ khỏi đồng hồ máy chủ | [Mô-đun quản lý thời gian](../order_care/core/time_context.py); kiểm thử ranh giới đạt [test_time_context.py](../tests/test_time_context.py); `business_time` cố định theo tình huống; UTC cho phiên, xác nhận 15 phút, duyệt 24 giờ; che mốc tương lai; ngày hẹn xét theo ngày địa phương |
| M0-11 | ☑ | Tạo quy tắc DEMO-1 máy đọc được | [Quy tắc máy đọc được](../data/rules/demo1_rules.json), [động cơ quy tắc](../order_care/rules/demo1.py); kiểm thử ranh giới đạt [test_demo1_rules.py](../tests/test_demo1_rules.py); đủ POL-01 đến POL-11, ranh giới 7 ngày, tiền centavo, xác nhận 15 phút và duyệt 24 giờ |
| M0-12 | ☑ | Tạo 8 tài liệu chính sách Việt/Anh | [Kho 8 tài liệu](../data/policies/), [JSON kho chính sách](../data/policies/policy_corpus.json), [tập lệnh](../scripts/build_policies.py); [kiểm thử](../tests/test_policies.py); dùng chung `clause_id`; hiệu lực 2016–2018 lấy từ quy tắc; kiểm tra mốc 7 ngày, thời hạn, yêu cầu duyệt và SHA-256; chưa có RAG |
| M0-13 | ☑ | Tạo tài khoản trình diễn | [Tệp tài khoản](../data/demo/accounts.json), [mô-đun tài khoản](../order_care/core/accounts.py), [tập lệnh sinh](../scripts/generate_demo_accounts.py); kiểm thử đạt [test_accounts.py](../tests/test_accounts.py); 4 khách, 1 nhân viên, 1 người duyệt, 1 vận hành; mật khẩu Argon2; không dùng ID Olist làm xác thực |
| M0-14 | ☑ | Tạo ít nhất 40 tình huống trình diễn và 12 hồ sơ duyệt mẫu | [43 tình huống](../data/demo/scenarios.json), [12 hồ sơ mẫu](../data/demo/sample_approvals.json), [tập lệnh](../scripts/generate_demo_fixtures.py); [kiểm thử](../tests/test_demo_fixtures.py); có đơn đầu vào, trường biến đổi và chủ đơn khớp fixtures; trạng thái duyệt tách kết quả thực thi; đây là dữ liệu mẫu, chưa phải kết quả chạy nghiệp vụ |
| M0-15 | ☑ | Tạo ít nhất 100 hội thoại phát triển và bộ 20 ca nhanh | [105 ca phát triển](../data/eval/dev_cases.json), [tập lệnh sinh](../scripts/build_evaluation_sets.py); kiểm thử đạt [test_eval_sets.py](../tests/test_eval_sets.py); bộ nhanh gồm đúng 3 chính sách, 3 tra cứu, 3 giao trễ, 3 hủy, 4 hoàn/duyệt, 4 quyền/lỗi |
| M0-16 | ☑ | Khóa đặc tả 200 ca nghiệm thu độc lập | [200 ca](../data/eval/acceptance_cases.json), [bản kê khóa](../data/eval/acceptance_manifest.json), [tập lệnh](../scripts/build_evaluation_sets.py); [kiểm thử](../tests/test_eval_sets.py); 40 nhóm mẫu với 5 biến thể mỗi nhóm; 140 ca Việt, 60 ca Anh; nhóm chính 30/35/25/25/35/50; có trạng thái đầu, bước xác nhận/duyệt, lỗi và trạng thái cuối mong đợi; chưa chạy nghiệm thu ứng dụng |
| M0-17 | ☑ | Kiểm tra tách bộ phát triển và nghiệm thu | [Tập lệnh](../scripts/verify_dataset_split.py); [kiểm thử](../tests/test_dataset_split.py); kiểm tra khách, đơn, ca, nhóm mẫu, nhóm tình huống và câu trùng sau chuẩn hóa; bản dịch/biến thể cùng phần; bộ nghiệm thu không xuất hiện trong demo hoặc kho chính sách |
| M0-18 | ☑ | Khởi tạo dữ liệu cố định độc lập với Kaggle — phần dữ liệu FR-23 | [Fixtures](../data/fixtures/), [bản kê](../data/fixtures/fixture-manifest.json), [lệnh khởi tạo](../scripts/init_fixtures.py); [kiểm thử](../tests/test_fixtures_mode.py); 60 đơn, 7 tài khoản, chính sách và 43 tình huống có tham chiếu hợp lệ; khởi tạo không đọc Olist raw; bộ ca đánh giá có dữ liệu đầu riêng; có [hướng dẫn khởi tạo](m0-setup.md) |

Điều kiện kết thúc M0: có báo cáo khảo sát, dữ liệu hợp lệ, DEMO-1, dữ liệu kiểm
thử cố định và bộ nghiệm thu khóa trước. Tải đủ tệp chưa hoàn thành M0.

## 3. M1 — Nghiệp vụ và quyền

Tham chiếu: tài liệu yêu cầu sản phẩm §3–6, §8–10 và §14. Quyền, tiền, cạnh
tranh và khôi phục phải qua kiểm thử trước khi nối LLM, tức mô hình ngôn ngữ.

| Mã | Xong | Công việc | Bằng chứng hoàn thành |
| --- | --- | --- | --- |
| M1-01 | ☑ | Tạo cấu trúc dữ liệu và quản lý thay đổi cấu trúc | [Mô hình SQLAlchemy](../order_care/db/models/), [AsyncSession](../order_care/db/session.py), [Alembic](../alembic/), [7 ca cấu trúc](../tests/test_m1_01_schema.py), [7 ca migration](../tests/test_m1_migrations.py); đạt trên PostgreSQL thật; liên kết bản dữ liệu và tình huống; ràng buộc thứ tự tin; khởi tạo từ sạch và đối chiếu mô hình đạt; nâng cấp giữ dữ liệu cũ; thiếu ánh xạ, sai khóa ngoại hoặc trùng thứ tự làm giao dịch bị hủy |
| M1-02 | ☑ | Xác thực và phân quyền — FR-01, NFR-05 | [Dịch vụ xác thực](../order_care/auth/service.py), [Lớp bảo vệ](../order_care/auth/guard.py), [Kiểm thử](../tests/test_m1_02_auth_rbac.py); 4/4 ca đạt: không đọc chéo đơn, ca, hội thoại, đề nghị; phản hồi đồng nhất; chỉ approver mới có quyền duyệt |
| M1-03 | ☑ | Tạo và lưu hội thoại | [3 API](../order_care/app.py), [dịch vụ](../order_care/conversations/service.py), [20 ca kiểm thử](../tests/test_m1_03_conversations.py), [hướng dẫn](m1-setup.md); đạt trên PostgreSQL thật; kiểm tra chủ sở hữu, vai trò và mã chống giả mạo; gửi lại cùng khóa trả cùng tin; đổi nội dung hoặc hội thoại trả xung đột; gửi đồng thời giữ thứ tự; phiên cơ sở dữ liệu mới đọc được lịch sử; lỗi trước commit không lưu tin hoặc khóa chống trùng |
| M1-04 | ☑ | Tra cứu đơn và thanh toán — FR-04, FR-05 | [2 API](../order_care/app.py), [dịch vụ](../order_care/orders/service.py), [schema phản hồi](../order_care/orders/schemas.py), [migration](../alembic/versions/d74e21a098b3_order_read_context.py), [32 ca kiểm thử](../tests/test_m1_04_orders.py); đạt trên PostgreSQL; phân trang theo chủ đơn; đơn không thuộc quyền và đơn thiếu cùng trả 404; tiền centavo không nhân theo số kỳ; thiếu thanh toán trả null; tiền âm, lệch 1 centavo hoặc phương thức chưa hỗ trợ có nhãn cần xem xét; tách bản chụp nguồn và giả lập; che mốc tương lai; khách không đổi ngày nghiệp vụ; dữ liệu đơn giữ nguyên sau đọc |
| M1-05 | ☑ | Kiểm tra điều kiện hành động — FR-07 | Trả `eligible`, `ineligible` hoặc `needs_review`, mã lý do, số tiền và điều khoản; dữ liệu thiếu, tiền lệch hoặc phương thức chưa hỗ trợ chuyển nhân viên |
| M1-06 | ☑ | Cấp đề nghị và nhận xác nhận khách — FR-08 | [Dịch vụ Quote](../order_care/quotes/service.py), [Schemas](../order_care/quotes/schemas.py), [Kiểm thử](../tests/test_m1_06_quotes.py); băm SHA-256 gắn đơn, tiền, lý do và điều khoản; mã xác nhận hết hạn 15 phút; đề nghị mới chuyển đề nghị cũ sang superseded |
| M1-07 | ☑ | Tạo hồ sơ giao trễ — FR-09 | [Dịch vụ Support](../order_care/support/service.py), [Schemas](../order_care/support/schemas.py), [Kiểm thử](../tests/test_m1_07_support.py); một ca mở cho cùng đơn và vấn đề; kiểm tra tính nhất quán giữa trạng thái giao hàng và phân loại lỗi; gửi lại trả ca hiện có |
| M1-08 | ☑ | Tạo đề nghị hủy — FR-10 | [Dịch vụ Action](../order_care/actions/service.py), [Schemas](../order_care/actions/schemas.py), [Kiểm thử](../tests/test_m1_08_cancel.py); yêu cầu confirmation_token hợp lệ; kiểm tra bất biến một đề nghị hoạt động mỗi đơn; hạn duyệt 24 giờ; đơn đã bàn giao không tự hủy |
| M1-09 | ☑ | Tạo đề nghị hoàn toàn đơn — FR-11 | [Dịch vụ Action](../order_care/actions/service.py), [Kiểm thử](../tests/test_m1_09_to_13_lifecycle.py); tiền hoàn lấy từ quote đã đối chiếu; khách và LLM không nhập tiền tùy ý; một đề nghị hoạt động mỗi đơn |
| M1-10 | ☑ | Quản lý vòng đời đề nghị | [Dịch vụ Action](../order_care/actions/service.py), [Kiểm thử](../tests/test_m1_09_to_13_lifecycle.py); hỗ trợ pending_approval, approved, rejected, expired, withdrawn, needs_reconfirmation; khách chỉ rút khi đang chờ duyệt |
| M1-11 | ☑ | Danh sách duyệt và quyết định — FR-12, FR-13 | [Dịch vụ Action](../order_care/actions/service.py), [API](../order_care/app.py), [Kiểm thử](../tests/test_m1_09_to_13_lifecycle.py); phân quyền approver; lọc trạng thái và phân trang; lý do bắt buộc và kiểm tra phiên bản; chặn xung đột quyết định đồng thời |
| M1-12 | ☑ | Kiểm tra lại trước thực thi | [Dịch vụ Action](../order_care/actions/service.py), [Kiểm thử](../tests/test_m1_09_to_13_lifecycle.py); kiểm tra đề nghị approved còn hạn; đối chiếu tổng tiền đã hoàn cộng yêu cầu không vượt thanh toán; chuyển needs_reconfirmation khi phát hiện bất thường |
| M1-13 | ☑ | Thực thi hủy/hoàn tiền mô phỏng — FR-14 | [Dịch vụ Action](../order_care/actions/service.py), [API](../order_care/app.py), [Kiểm thử](../tests/test_m1_09_to_13_lifecycle.py); yêu cầu idempotency_key; cập nhật trạng thái đơn; ghi nhận kết quả và nhật ký kiểm toán AuditEvent trong cùng giao dịch |
| M1-14 | ☑ | Chặn yêu cầu cạnh tranh và vượt tiền | [Dịch vụ Action](../order_care/actions/service.py), [Kiểm thử](../tests/test_m1_14_to_18_concurrency.py); khóa dòng đơn bằng with_for_update; tổng tiền hoàn thành công cộng giữ chỗ không vượt thanh toán; chặn đề nghị hoạt động đồng thời |
| M1-15 | ☑ | Chống trùng ở cơ sở dữ liệu | [Dịch vụ Action](../order_care/actions/service.py), [Kiểm thử](../tests/test_m1_14_to_18_concurrency.py); ghi nhận IdempotencyRecord bảng audit; cùng khóa và nội dung trả cùng kết quả; khác nội dung trả 409 |
| M1-16 | ☑ | Thử lại và khôi phục — FR-15, NFR-04 | [Dịch vụ Action](../order_care/actions/service.py), [Kiểm thử](../tests/test_m1_14_to_18_concurrency.py); quản lý quyền thực thi Lease có hạn; nhận lại quyền khi quá hạn; thử lại tự động tối đa 2 lần; vượt mức chuyển failed_final và needs_reconfirmation |
| M1-17 | ☑ | Đọc trạng thái ca và kết quả — FR-16 | [Dịch vụ Action](../order_care/actions/service.py), [API](../order_care/app.py), [Kiểm thử](../tests/test_m1_14_to_18_concurrency.py); phân quyền chủ sở hữu 404 cho khách khác; phân biệt trạng thái duyệt status với execution_status; trạng thái bền vững |
| M1-18 | ☑ | Chuyển nhân viên và quản lý ca — FR-17 | [Dịch vụ Support](../order_care/support/service.py), [API](../order_care/app.py), [Kiểm thử](../tests/test_m1_14_to_18_concurrency.py); phân quyền agent/ops; lọc trạng thái danh sách; cập nhật trạng thái và ghi chú kèm dấu thời gian tác nhân |
| M1-19 | ☑ | Nhật ký kiểm toán — FR-19 | [Dịch vụ Action](../order_care/actions/service.py), [Dịch vụ Support](../order_care/support/service.py), [Kiểm thử](../tests/test_m1_21_invariants_audit.py); ghi nhận AuditEvent trong cùng giao dịch cơ sở dữ liệu cho mọi thay đổi trạng thái |
| M1-20 | ☑ | Chuẩn hóa lỗi và bảo vệ đầu vào | [API](../order_care/app.py), [Kiểm thử](../tests/test_m1_21_invariants_audit.py); chuẩn hóa phản hồi lỗi 401/403/404/409/422/429/503; có mã lỗi ổn định và X-Trace-Id; giới hạn tần suất phía máy chủ |
| M1-21 | ☑ | Kiểm thử độc lập với LLM | [Kiểm thử](../tests/test_m1_21_invariants_audit.py); kiểm chứng toàn diện 10 bất biến bắt buộc tại PRD §9.3; 195 ca kiểm thử tự động đạt 100% không phụ thuộc mô hình |

Điều kiện kết thúc M1: các bất biến tài liệu yêu cầu sản phẩm §9.3 đều có kiểm
thử đạt. Chưa nối LLM khi kiểm thử quyền, tiền hoặc chống trùng còn lỗi.

## 4. M2 — Hội thoại có nguồn và công cụ

Tham chiếu: tài liệu yêu cầu sản phẩm §7, §10–11 và §15–16. RAG là bước truy
xuất điều khoản để hỗ trợ câu trả lời.

| Mã | Xong | Công việc | Bằng chứng hoàn thành |
| --- | --- | --- | --- |
| M2-01 | ☑ | Kết nối mô hình qua cấu hình môi trường | [Cấu hình](../order_care/llm/config.py), [Client](../order_care/llm/client.py), [Kiểm thử](../tests/test_m2_01_llm_client.py); 9/9 ca kiểm thử đạt: hỗ trợ Google/OpenAI, nạp từ .env, chặn vượt ngân sách 2,50 USD, báo lỗi thiếu khóa, xử lý lỗi hạn mức |
| M2-02 | ☑ | Duy trì ngữ cảnh nhiều lượt — FR-02 | [Quản lý ngữ cảnh](../order_care/conversations/context.py), [Kiểm thử](../tests/test_m2_02_context.py); 8/8 ca kiểm thử đạt: hiểu "đơn đó", hỏi lại khi nhiều đơn, đổi đơn vô hiệu hóa đề nghị cũ, cách ly phiên và chặn đọc chéo |
| M2-03 | ☑ | Nhận nhiều ý định — FR-03 | [Điều phối ý định](../order_care/conversations/intent.py), [Kiểm thử](../tests/test_m2_03_intent.py); 8/8 ca kiểm thử đạt: phân biệt câu hỏi chính sách với lệnh hủy/hoàn, hỏi phần thiếu, tách tác động và vô hiệu hóa đề nghị khi đổi ý |
| M2-04 | ☑ | Tạo kho chính sách và truy xuất — FR-06 | [Kho chính sách](../order_care/policies/service.py), [Vector](../order_care/policies/embeddings.py), [Kiểm thử](../tests/test_m2_04_policy_search.py); 8/8 ca kiểm thử đạt: nạp 19 điều khoản dual-language (38 bản ghi), cosine ranking, lọc ngôn ngữ/phiên bản/ngày, giới hạn 5 đoạn, độc lập dữ liệu đơn |
| M2-05 | ☑ | Hiển thị nguồn trích chính xác | [API](../order_care/app.py), [Dịch vụ](../order_care/policies/service.py), [Kiểm thử](../tests/test_m2_05_citations.py); 5/5 ca kiểm thử đạt: xác thực nguồn trích đúng phiên bản, thiếu hoặc sai chuyển needs_review, định dạng liên kết mở được, API GET /policies/{version}/clauses/{id} |
| M2-06 | ☑ | Cấp đúng 7 công cụ trong tài liệu yêu cầu sản phẩm §10.1 | [Công cụ](../order_care/agent/tools.py), [Kiểm thử](../tests/test_m2_06_tools.py); 9/9 ca kiểm thử đạt: cấp đúng 7 công cụ theo PRD §10.1, gắn danh tính và phân quyền máy chủ, chặn hoàn toàn công cụ duyệt/thực thi tiền |
| M2-07 | ☑ | Tạo chu trình chọn công cụ và xử lý kết quả | [Điều phối tác tử](../order_care/agent/orchestrator.py), [Kiểm thử](../tests/test_m2_07_to_11_orchestrator.py); chu trình ReAct gọi công cụ, kiểm tra lược đồ/quyền, tổng hợp kết quả và xử lý lỗi |
| M2-08 | ☑ | Áp giới hạn một lượt — FR-18 | [Điều phối tác tử](../order_care/agent/orchestrator.py), [Kiểm thử](../tests/test_m2_07_to_11_orchestrator.py); giới hạn 6 model calls, 8 tool calls, 30s timeout, 12.000 in / 2.000 out tokens, tin nhắn tối đa 4.000 ký tự |
| M2-09 | ☑ | Chống chỉ dẫn giả và phát ngôn sai | [Điều phối tác tử](../order_care/agent/orchestrator.py), [Kiểm thử](../tests/test_m2_07_to_11_orchestrator.py); phát hiện và chặn chỉ dẫn giả, không chạy mã/SQL/URL tùy ý, lời khách không vượt qua bộ kiểm tra nghiệp vụ |
| M2-10 | ☑ | Giữ kết luận khớp kết quả máy chủ | [Điều phối tác tử](../order_care/agent/orchestrator.py), [Kiểm thử](../tests/test_m2_07_to_11_orchestrator.py); kiểm tra neo (grounding) phát hiện tuyên bố hoàn/hủy giả, đính chính theo trạng thái máy chủ |
| M2-11 | ☑ | Lưu truy vết và chỉ số — FR-20, NFR-06, NFR-09 | [Điều phối tác tử](../order_care/agent/orchestrator.py), [Kiểm thử](../tests/test_m2_07_to_11_orchestrator.py); ghi nhận AuditEvent với trace_id, thời gian, tokens, che bí mật, không lưu suy luận nội bộ |
| M2-12 | ☑ | Chạy bộ 20 ca phát triển | [Bộ ca nhanh](../tests/test_m2_12_dev_cases.py); 35/35 ca kiểm thử đạt trên 20 ca phát triển: 3 chính sách, 3 tra cứu, 3 giao trễ, 3 hủy, 4 hoàn/duyệt, 4 quyền/lỗi |

Điều kiện kết thúc M2: bộ 20 ca đạt; tác tử không bỏ qua kiểm tra nghiệp vụ.

## 5. M3 — Giao diện toàn luồng

Tham chiếu: tài liệu yêu cầu sản phẩm §4 và §12. Ưu tiên luồng giao trễ → xác
nhận → duyệt → hoàn tiền mô phỏng trước. Năm luồng vẫn bắt buộc trước nghiệm thu
bản đầu.

| Mã | Xong | Công việc | Bằng chứng hoàn thành |
| --- | --- | --- | --- |
| M3-01 | ☑ | Đăng nhập và hiển thị đúng vai trò | [Giao diện React](../frontend/src/components/auth/LoginView.tsx), [API](../order_care/app.py), [Kiểm thử](../tests/test_m3_01_auth_ui.py); 4/4 ca kiểm thử đạt; giao diện SPA React Vite chuyển đổi vai trò Khách, Nhân viên, Người duyệt, cấm truy cập chéo |
| M3-02 | ☑ | Hội thoại Việt/Anh và chọn đơn — FR-24 | [Giao diện React](../frontend/src/components/customer/CustomerView.tsx), [OrderDetailCard](../frontend/src/components/customer/OrderDetailCard.tsx), [StatusBadge](../frontend/src/components/common/StatusBadge.tsx), [Kiểm thử](../tests/test_m3_02_conversation_ui.py); thẻ đơn hiển thị đủ mã 32 ký tự kèm nút sao chép, nguồn Olist/giả lập, lộ trình mốc thời gian, nhãn trường thiếu, tiền BRL centavo, cảnh báo trễ hạn; hội thoại song ngữ Việt/Anh và trợ lý xưng "Tôi" |
| M3-03 | ☑ | Mở điều khoản từ câu trả lời | [Ngăn kéo điều khoản](../frontend/src/components/customer/PolicyClauseDrawer.tsx), [API](../order_care/app.py), [Kiểm thử](../tests/test_m3_03_policy_drawer.py); 4/4 ca kiểm thử đạt; xem tên chính sách, phiên bản DEMO-1.0, chủ đề, hiệu lực, chuyển đổi song ngữ VI/EN, theo dõi lịch sử điều khoản từng dùng trong hội thoại, chặn truy cập 401 khi chưa xác thực |
| M3-04 | ☑ | Thẻ xác nhận hủy/hoàn tiền | [ActionQuoteCard](../frontend/src/components/customer/ActionQuoteCard.tsx), [API](../order_care/app.py), [Kiểm thử](../tests/test_m3_04_to_12_full_flows.py); thẻ đề xuất hiển thị mã đơn, đếm ngược 15 phút, số tiền BRL centavo, căn cứ điều khoản, cảnh báo rủi ro; xác nhận gửi trực tiếp từ trình duyệt tới máy chủ qua POST /action-requests/{cancel,refund} kèm token hợp lệ |
| M3-05 | ☑ | Theo dõi ca sau khi đóng hoặc tải lại trang | [CustomerCasesDrawer](../frontend/src/components/customer/CustomerCasesDrawer.tsx), [API](../order_care/app.py), [Kiểm thử](../tests/test_m3_04_to_12_full_flows.py); lưu trữ và hiển thị danh sách hồ sơ khiếu nại (support cases) và yêu cầu hủy/hoàn tiền (action requests) kèm trạng thái, mốc thời gian, hướng dẫn bước tiếp theo; cho phép rút yêu cầu chờ duyệt; dữ liệu lưu DB không mất khi tải lại |
| M3-06 | ☑ | Màn hình duyệt | [ApproverView](../frontend/src/components/approver/ApproverView.tsx), [API](../order_care/app.py), [Kiểm thử](../tests/test_m3_04_to_12_full_flows.py); danh sách yêu cầu có bộ lọc theo trạng thái; đặt chi tiết đề xuất cạnh bằng chứng đơn hàng; bắt buộc nhập lý do duyệt/từ chối; khóa lạc quan chống xung đột phiên bản; thực thi mô phỏng idempotency tách biệt sau khi duyệt |
| M3-07 | ☑ | Màn hình nhân viên | [AgentView](../frontend/src/components/agent/AgentView.tsx), [API](../order_care/app.py), [Kiểm thử](../tests/test_m3_04_to_12_full_flows.py); bảng phân luồng ca hỗ trợ; xem chi tiết loại vấn đề, nguồn, mã khách hàng, ghi chú; nút tiếp nhận xử lý chuyển trạng thái sang in_progress và ghi nhận nội bộ; không tự động chuyển trạng thái trước thao tác |
| M3-08 | ☑ | Trang vận hành tối thiểu | [OpsView](../frontend/src/components/ops/OpsView.tsx), [API](../order_care/app.py), [Kiểm thử](../tests/test_m3_04_to_12_full_flows.py); hiển thị trạng thái sức khỏe hệ thống, bộ đếm KPI telemetry (tổng yêu cầu, duyệt, khiếu nại, độ trễ trung bình, lỗi, liên kết trace); tách biệt hoàn toàn khỏi luồng giao diện khách hàng |
| M3-09 | ☑ | Trạng thái tải, rỗng, lỗi và mất quyền | [LoadingSpinner](../frontend/src/components/common/LoadingSpinner.tsx), [ErrorMessage](../frontend/src/components/common/ErrorMessage.tsx), [API Client](../frontend/src/api/index.ts), [Kiểm thử](../tests/test_m3_04_to_12_full_flows.py); xử lý trạng thái chờ, rỗng, lỗi mạng có thông báo rõ ràng; tự động điều hướng về màn hình đăng nhập khi nhận 401; RFC 7807 problem details đồng bộ từ máy chủ |
| M3-10 | ☑ | Phân biệt nguồn dữ liệu và thao tác mô phỏng | [DemoBanner](../frontend/src/components/common/DemoBanner.tsx), [OrderDetailCard](../frontend/src/components/customer/OrderDetailCard.tsx), [Kiểm thử](../tests/test_m3_04_to_12_full_flows.py); banner trình diễn màu vàng cam cố định ở đầu mọi màn hình; phân biệt rõ dữ liệu Olist thật vs giả lập synthetic; kết quả thực thi hoàn tiền mang nhãn simulated_succeeded; chống chèn mã/HTML |
| M3-11 | ☑ | Kiểm tra kích thước và khả năng tiếp cận — NFR-10 | [Tailwind Config & CSS](../frontend/src/index.css), các thành phần giao diện; thiết kế đáp ứng từ di động 390 px đến màn hình rộng 1440 px; cuộn ngang bảng duyệt mượt mà; hỗ trợ phím chuyển ô (Tab, Shift+Tab, Enter, Escape); chỉ báo focus rõ ràng; kết hợp nhãn chữ và màu sắc |
| M3-12 | ☑ | Kiểm thử 5 luồng qua giao diện | [Kiểm thử toàn luồng](../tests/test_m3_04_to_12_full_flows.py); 9/9 ca kiểm thử đạt; bao phủ đầy đủ 5 luồng: (1) tra cứu đơn hàng, (2) tra cứu điều khoản song ngữ, (3) khiếu nại giao trễ, (4) xác nhận hủy đơn qua token, (5) duyệt hoàn tiền kèm lý do và thực thi mô phỏng |

Điều kiện kết thúc M3: các luồng chính và lỗi chạy được qua giao diện.

## 6. M4 — Vận hành, nghiệm thu và bàn giao

Tham chiếu: tài liệu yêu cầu sản phẩm §13–18. FR-22 thuộc phần đánh giá tự động
bên dưới. Kiểm thử toàn bộ không thay kiểm thử tại từng mốc.

| Mã | Xong | Công việc | Bằng chứng hoàn thành |
| --- | --- | --- | --- |
| M4-01 | ☐ | Đóng gói trong môi trường chạy cô lập; tạo cấu hình mẫu | Có cấu hình không chứa bí mật; khởi tạo cơ sở dữ liệu, chính sách và tài khoản; ghi phiên bản phụ thuộc |
| M4-02 | ☐ | Chạy lại từ môi trường sạch — NFR-08 | Hướng dẫn chạy được với dữ liệu kiểm thử cố định hoặc Olist; cùng dữ liệu, chính sách và giá trị khởi tạo bộ sinh dữ liệu tạo cùng tình huống; mô hình giả được ghi nhãn rõ |
| M4-03 | ☐ | Kiểm tra mất dịch vụ phụ thuộc | LLM lỗi vẫn đọc được dữ liệu đã lưu; RAG lỗi không kết luận chính sách thiếu nguồn; cơ sở dữ liệu lỗi không xác nhận ghi thành công |
| M4-04 | ☐ | Kiểm tra đặt lại, sao lưu và khôi phục — NFR-07 | Chỉ người vận hành đặt lại; có xác nhận; không đặt lại lúc thực thi; không sửa Olist; khôi phục đúng số hồ sơ và tổng tiền |
| M4-05 | ☐ | Kiểm tra nhật ký và quyền truy cập dữ liệu | Không có khóa, mật khẩu, dữ liệu phiên trình duyệt hoặc mã xác thực trong nhật ký; truy vết cần xác thực; dữ liệu trình diễn có quy tắc lưu đến đặt lại; không công bố dữ liệu nguồn ngoài quyền sử dụng |
| M4-06 | ☐ | Đo độ trễ — NFR-01, NFR-02 | p95 hội thoại ≤ 15 giây, hạn cứng 30 giây; p95 API đọc ≤ 500 ms, ghi ≤ 1 giây; báo phần cứng, mô hình, mạng và cả yêu cầu lỗi |
| M4-07 | ☐ | Thử tải trình diễn — NFR-03 | 5 người đồng thời trong 15 phút, ít nhất 100 lượt; không mất ghi hoặc vượt giới hạn tiền |
| M4-08 | ☐ | Xây bộ chấm tự động — FR-22 | Chấm quy tắc, công cụ, quyền, nguồn và dữ liệu cuối; phần ngôn ngữ có quy trình người đọc; không lấy từ “thành công” làm bằng chứng nghiệp vụ |
| M4-09 | ☐ | Chạy 200 ca nghiệm thu với LLM thật | Chạy ít nhất 1 lượt; 50 ca quyền/lỗi chạy thêm 2 lượt; lưu cấu hình, kết quả từng ca, lỗi, số đơn vị văn bản và ngân sách |
| M4-10 | ☐ | Đạt chất lượng hội thoại | Thành công toàn bộ ≥ 90%; từng ngôn ngữ ≥ 85%; chính xác sự kiện ≥ 98%; báo riêng từng nhóm và ngôn ngữ |
| M4-11 | ☐ | Đạt chất lượng truy xuất và trích dẫn | Recall@5 ≥ 90% trên tối thiểu 50 câu có điều khoản chuẩn; trích dẫn hỗ trợ đúng ≥ 95%; khẳng định chính sách có nguồn đạt 100% |
| M4-12 | ☐ | Đạt các điều kiện bắt buộc về quyền và tiền | 0 thao tác vượt quyền/bỏ duyệt, 0 hồ sơ hoặc khoản hoàn trùng, 0 sai/vượt tiền; giữ 100% kết quả đã được ghi nhận trong giao dịch sau khởi động lại |
| M4-13 | ☐ | Người đọc kiểm tra kết quả | Đọc ít nhất 40 ca theo nhóm/ngôn ngữ, cộng mọi ca máy chấm sai hoặc mâu thuẫn; ghi nhận kết luận và lỗi |
| M4-14 | ☐ | Chạy đủ 9 kịch bản trình diễn tài liệu yêu cầu sản phẩm §18.1 | Có bằng chứng cho ngữ cảnh nhiều lượt, nguồn chính sách, hoàn tiền sau duyệt, gửi lại, từ chối, đơn đổi trạng thái, chặn đọc chéo và khởi động lại |
| M4-15 | ☐ | Đối chiếu toàn bộ yêu cầu P0 | Mỗi FR-01 đến FR-24, NFR-01 đến NFR-10 và điều kiện tài liệu yêu cầu sản phẩm §18 có liên kết tới kiểm thử hoặc bằng chứng; không còn lỗi chặn nghiệm thu |
| M4-16 | ☐ | Bàn giao bản trình diễn và báo cáo | Có hướng dẫn chạy, nhập dữ liệu, tài khoản, đánh giá, sao lưu/khôi phục; báo cả thành công và thất bại, độ trễ, số đơn vị văn bản, chi phí khi có đơn giá, môi trường và giới hạn mô phỏng |

Chỉ hoàn thành bản đầu khi toàn bộ mục bắt buộc có bằng chứng. Lỗi quyền, bỏ
duyệt, trùng thực thi hoặc tiền chặn nghiệm thu dù điểm tổng đạt. Phép đo trên
bộ ca hữu hạn không chứng minh an toàn tuyệt đối.

## 7. Phần tùy chọn và ngoài bản đầu

Các mục dưới đây không chặn nghiệm thu P0. Chúng cần nhu cầu và phạm vi riêng
trước khi triển khai. Đề xuất đánh giá bổ sung không sửa tài liệu yêu cầu sản
phẩm.

| Mã | Mức | Xong | Công việc | Điều kiện xem xét |
| --- | --- | --- | --- | --- |
| E-01 | Đề xuất bổ sung | ☐ | So tác tử với quy trình cố định trên cùng bộ ca | Cần đo lợi ích của cách điều phối; so thành công, số lượt hỏi lại, độ trễ và chi phí |
| E-02 | P1 | ☐ | Bổ sung Bitext — FR-25 | Cần thêm cách diễn đạt tiếng Anh; chốt bản dữ liệu, nguồn, giấy phép và nhóm gần trùng; không dùng đáp án gốc làm chính sách |
| E-03 | P1 | ☐ | Kiểm tra phụ bằng ABCD hoặc τ-bench | Cần kiểm tra ngoài bộ ca dự án; chốt phiên bản và ánh xạ môi trường; không so điểm giữa các môi trường khác nhau |
| E-04 | P1 | ☐ | Bổ sung bộ lọc và báo cáo vận hành | Có nhu cầu thực sau khi dùng trang vận hành tối thiểu |
| E-05 | P2 | ☐ | Hoàn tiền từng mặt hàng, đổi hàng, kho và giao hàng thật | Có yêu cầu nghiệp vụ và thiết kế xử lý lỗi tương ứng |
| E-06 | P2 | ☐ | Cổng thanh toán, thư điện tử/tin nhắn SMS và nền tảng bán hàng thật | Có nguồn dữ liệu được phép dùng, quyền truy cập và thiết kế tích hợp riêng; bản trình diễn hiện tại không chứng minh giao dịch thật |
| E-07 | P2 | ☐ | Đa cửa hàng, đa tiền tệ, giọng nói và ứng dụng di động | Có trường hợp sử dụng thứ hai đã xác nhận |
| E-08 | P2 | ☐ | Huấn luyện lại mô hình hoặc nhiều tác tử tự trị | Có lỗi cụ thể và phép đo chứng minh giải pháp hiện tại không đủ |
| E-09 | Ngoài trình diễn | ☐ | Kiểm chứng nhu cầu thương mại | Phỏng vấn nhóm cửa hàng cụ thể; đo thời gian nhân viên xử lý ca và mức sẵn sàng trả tiền; xác định quyền sử dụng dữ liệu và chính sách lưu giữ trước dùng thật |

Chưa ấn định lịch hoàn thành M1–M4. M1-01–M1-03 có kiểm thử PostgreSQL và
API đạt. Lượt kiểm tra ngày 26/10/2026 đạt 113 ca cùng 39 kiểm tra con;
không có ca bỏ qua. Bộ kiểm thử M1 chỉ tạo và xóa schema tạm trong cơ sở
dữ liệu kiểm thử. Cơ sở dữ liệu ứng dụng chưa được nâng cấp trong lượt này.
Các phép đo mô hình, tải, chi phí thực tế và nghiệm thu toàn ứng dụng còn
thuộc các mốc sau.
