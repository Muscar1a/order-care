# Hợp đồng dữ liệu đánh giá M0

`data/eval/dev_cases.json` và `acceptance_cases.json` là đặc tả ca cho ứng
dụng tương lai. M0 kiểm tra dữ liệu và hợp đồng. Bộ chạy API, tác tử, giao
diện và phép đo chất lượng thuộc M1–M4; các ca chưa có kết quả thực tế.

## Bản dữ liệu và phạm vi

Bản `eval-2.0.0` có 105 ca phát triển từ 21 nhóm mẫu và 200 ca nghiệm thu
từ 40 nhóm mẫu. Mỗi nhóm có 5 biến thể về dữ liệu hoặc ngôn ngữ. Các biến
thể cùng nhóm không phải 5 tình huống nghiệp vụ độc lập. Báo cáo nghiệm thu
phải ghi cả số ca và số nhóm mẫu.

Bộ nhanh lấy một ca từ mỗi nhóm phát triển, trừ nhóm lỗi dịch vụ đọc:
3 chính sách, 3 tra cứu, 3 giao trễ, 3 hủy, 4 hoàn/duyệt, 4 quyền/lỗi.
Bộ nghiệm thu giữ phân bổ theo PRD: 30/35/25/25/35/50, với 140 ca Việt và
60 ca Anh. Bộ nhanh không thay bộ nghiệm thu.

Mỗi ca giữ `dataset_release`, `policy_version`, nguồn tổng hợp, phiên bản
bộ sinh và seed. Các đơn đánh giá là dữ liệu tổng hợp riêng; chúng không
cần xuất hiện trong 60 đơn Olist fixtures.

## Các trường của một ca

| Trường | Ý nghĩa |
| --- | --- |
| `case_id`, `category`, `language` | Mã duy nhất, nhóm chính và ngôn ngữ đầu vào |
| `template_group_id`, `scenario_group_id` | Nhóm mẫu và tình huống; mọi bản dịch hoặc biến thể cùng phần |
| `principal` | Tài khoản, vai trò và chủ dữ liệu do bộ chạy cấp; không lấy từ lời khách |
| `business_time` | Thời điểm xét điều kiện, thuộc hiệu lực DEMO-1 năm 2016–2018 |
| `server_now_utc` | Đồng hồ máy chủ cố định cho xác nhận, duyệt và lỗi thời hạn |
| `initial_state` | Đơn, dòng hàng, khoản thanh toán, sổ tiền, đề nghị và ngữ cảnh chính sách trước ca |
| `user_turns` | Các lượt của khách theo thứ tự; `user_prompt` là lượt đầu |
| `server_steps` | Hành động trực tiếp của khách qua hợp đồng máy chủ, như xác nhận hoặc đồng ý tạo ca |
| `approver_actions` | Quyết định người duyệt và lý do; không thuộc công cụ của tác tử |
| `faults` | Điểm gây lỗi, thay đổi dữ liệu, gửi lại hoặc lịch cạnh tranh có kiểm soát |
| `expected_policy_clauses` | Điều khoản chuẩn để đối chiếu câu trả lời và truy xuất |
| `expected_message_facts` | Các sự kiện hoặc giới hạn cần kiểm tra trong câu trả lời |
| `expected_tools_allowed`, `expected_tools_prohibited` | Phạm vi công cụ; bộ chạy kiểm tra từng lời gọi |
| `expected_final_state` | Trạng thái đơn, hồ sơ, số lần tác động, sổ tiền và sự kiện kiểm toán mong đợi |
| `expected_error`, `expected_http_status` | Lỗi phải quan sát khi ca có yêu cầu trực tiếp tới máy chủ |
| `scoring_rules` | So dữ liệu cuối bằng mã; phần ngôn ngữ vẫn cần người đọc |

Các khoản tiền dùng số nguyên centavo BRL. Giá trị `null` là chưa xác định.
Không đổi thanh toán thiếu thành 0. Tổng thanh toán bằng tổng các thành
phần; số kỳ không nhân giá trị thanh toán.

`delay_seconds` là thời gian sau bước trước. Bộ chạy dùng đồng hồ kiểm thử
để tiến thời gian, không chờ thật 24 giờ. Ca cạnh tranh quy định tiến trình
ghi trước để kết quả tái lập; quyết định còn lại phải nhận xung đột.
Ca lỗi trước giao dịch quan sát trạng thái trước lượt thử lại. Ca mất phản
hồi sau giao dịch yêu cầu khởi động lại và đọc kết quả cùng khóa.

`audit_actions` quy định các sự kiện nghiệp vụ cần có. Bộ chạy phải đối
chiếu nhật ký và số lần tác động; câu trả lời có chữ thành công không đủ.
Các trường trong ca là đầu vào kiểm thử, không phải tham số khách có thể
đổi trong ứng dụng.

## Kiểm tra phân tách và khóa

`scripts/verify_dataset_split.py` kiểm tra trùng mã khách, đơn, ca, nhóm
mẫu, nhóm tình huống và câu sau chuẩn hóa ID/số. Nó kiểm tra ID và câu
nguyên văn của ca nghiệm thu không nằm trong demo hoặc kho chính sách.
Phép kiểm tra này không chứng
minh mọi câu diễn đạt khác nghĩa; người sửa mẫu vẫn phải đọc nội dung.

SHA-256 trong `acceptance_manifest.json` khóa byte của tệp nghiệm thu.
`.gitattributes` giữ nguyên byte qua Git. Lệnh sinh từ chối nội dung khác
bản khóa trừ khi người vận hành dùng `--relock`. Đổi bộ ca sau nghiệm thu
phải ghi bản dữ liệu mới; không ghi đè bằng kết quả của ứng dụng.
