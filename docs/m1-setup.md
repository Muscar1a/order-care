# Khởi tạo và kiểm tra M1-01–M1-04

Phạm vi hiện có gồm cấu trúc PostgreSQL, dịch vụ xác thực, ba API hội
thoại và hai API tra cứu đơn. Chưa có giao diện, API đăng nhập, tác tử,
duyệt hoặc thực thi tiền. M1-05 và các mốc sau tiếp tục theo
[checklist](checklist.md).

## Kiểm thử với PostgreSQL

Docker Compose cung cấp PostgreSQL 17 và extension `vector`. Tệp `.env`
đặt `DATABASE_URL` cho ứng dụng và `TEST_DATABASE_URL` cho cơ sở dữ liệu
kiểm thử riêng. Chạy từ thư mục dự án:

```powershell
docker compose up -d db
.\.venv\Scripts\python.exe -m pytest -q
```

Fixtures M1 tạo schema có mã ngẫu nhiên trong cơ sở dữ liệu kiểm thử.
Chúng chạy Alembic từ sạch, đối chiếu mô hình và tạo dữ liệu tổng hợp
riêng. Chúng xóa schema tạm sau kiểm thử; không đặt lại bảng `public`.
Cơ sở dữ liệu kiểm thử cần có extension `vector` và quyền tạo schema.

Lượt ngày 26/10/2026 đạt 145 ca cùng 39 kiểm tra con, không có ca bỏ qua.
Các ca M1 kiểm tra quyền, phiên hết hạn/thu hồi, mã chống giả mạo, gửi lại,
hai yêu cầu đồng thời, đọc lịch sử bằng phiên mới và lỗi trước commit.
Các ca migration kiểm tra dữ liệu cũ, nguồn thiếu, khóa ngoại lỗi và
thứ tự trùng. API còn qua kiểm tra HTTP với Uvicorn thật: tạo hội thoại,
gửi tin, gửi lại và đọc lịch sử trên PostgreSQL. Máy chủ thử và schema tạm
đã được dọn sau kiểm tra. Những ca này không thay nghiệm thu toàn ứng dụng M4.

M1-04 có 32 ca kiểm thử tiền, phân trang, chủ đơn, phiên hết hạn/thu hồi,
vai trò, dữ liệu thiếu, khóa ngoại và ngữ cảnh tình huống. Hai API dùng
ASGI với PostgreSQL thật; mỗi yêu cầu mở phiên cơ sở dữ liệu mới.

## Nâng cấp cơ sở dữ liệu ứng dụng

Cơ sở dữ liệu ứng dụng cần có extension `vector` trước Alembic. Với bản
mới chưa có tình huống hoặc đề nghị hành động, chạy:

```powershell
.\.venv\Scripts\python.exe -m alembic upgrade head
.\.venv\Scripts\python.exe -m alembic check
```

Với bản cũ, xác định bản dữ liệu của từng tình huống và đề nghị trước khi
nâng cấp. Tạo tệp JSON cục bộ với cấu trúc dưới đây. Thay các ID ví dụ
bằng ID thật; bản dữ liệu tương ứng phải có trong `dataset_releases`:

```json
{
  "scenarios": {
    "scenario-id": "dataset-release-id"
  },
  "action_requests": {
    "request-id": "dataset-release-id"
  }
}
```

```powershell
.\.venv\Scripts\python.exe -m alembic -x dataset_release_map=release-map.local.json upgrade head
.\.venv\Scripts\python.exe -m alembic check
```

Thiếu ánh xạ hoặc bản dữ liệu không tồn tại làm migration thất bại.
Mã tình huống không tồn tại hoặc số thứ tự tin bị trùng cũng chặn nâng
cấp. PostgreSQL hủy toàn bộ giao dịch migration khi có lỗi; không tự
gán nguồn, sửa thứ tự hoặc xóa dữ liệu cũ.

Revision M1-04 là `d74e21a098b3`. Nó thêm `source_type`,
`dataset_release_id` và `scenario_id` vào đơn. Hai ID có khóa ngoại.
Các cột cho phép null để giữ dữ liệu cũ chưa xác định nguồn. Migration
không tự gán bản dữ liệu hoặc tình huống. PostgreSQL ứng dụng cục bộ
được nâng lên revision này ngày 26/10/2026; đối chiếu model đạt.

## API hội thoại

```powershell
.\.venv\Scripts\python.exe -m uvicorn order_care.app:app --reload
```

Trên Windows, chế độ `--reload` dùng vòng lặp Selector mà Psycopg yêu
cầu. Lệnh trên dành cho phát triển cục bộ.

- `POST /conversations`: tạo hội thoại; chỉ khách hàng có quyền.
- `POST /conversations/{id}/messages`: nhận tin của chủ hội thoại.
- `GET /conversations/{id}`: đọc lịch sử theo quyền, có `limit` và `offset`.

API đọc cookie `order_care_session` từ phiên do `AuthService` cấp. Mọi
yêu cầu ghi cần header `X-CSRF-Token` khớp phiên. Kiểm thử cấp phiên
trực tiếp qua dịch vụ; chưa có API đăng nhập hoặc màn hình cấp cookie.
Lệnh khởi tạo M0 vẫn ghi SQLite; nó chưa nhập tài khoản hay đơn vào
PostgreSQL. Dữ liệu tổng hợp M1 trong kiểm thử nằm riêng trong schema tạm.

Tin nhắn gồm `content` và `idempotency_key`; không nhận danh tính, vai trò
hoặc mã tình huống từ khách. Giữ nguyên khóa khi gửi lại cùng yêu cầu.
Cùng tài khoản dùng lại khóa cho nội dung hoặc hội thoại khác nhận 409.
`turn_id` bằng ID tin khách đã lưu; nó xác định lượt tiếp nhận ở M1-03,
chưa biểu thị tác tử hoàn tất xử lý. API chỉ trả thành công sau commit.

## API tra cứu đơn và thanh toán

- `GET /orders?limit=20`: đọc đơn của khách đang đăng nhập.
- `GET /orders?limit=20&after=<next_cursor>`: đọc trang tiếp theo.
- `GET /orders/{order_id}`: đọc chi tiết đơn của khách.

`limit` nằm trong khoảng 1–100. Phản hồi danh sách gồm `orders` và
`next_cursor`; cursor bằng null khi hết trang. API lấy chủ đơn từ phiên
và ngày nghiệp vụ từ cơ sở dữ liệu. Hai API này chỉ dành cho vai trò
`customer` có ánh xạ khách hợp lệ.
Phiên thiếu hoặc hết hiệu lực nhận 401; tài khoản không có quyền nhận
403; đơn thiếu hoặc thuộc khách khác cùng nhận 404. Tình huống thiếu
ngữ cảnh hợp lệ nhận 503.

`money` chứa các tổng BRL bằng số nguyên centavo. Máy chủ tính riêng
tổng mặt hàng, phí vận chuyển và thanh toán. Số kỳ trả góp không nhân
với giá trị thanh toán. Thiếu dòng thanh toán trả null; tổng đơn vẫn
hiển thị nếu các dòng hàng hợp lệ. Tiền âm, tổng lệch bất kỳ hoặc phương
thức chưa hỗ trợ tạo `data_quality=needs_review` với mã trong `issues`.

`missing_fields` liệt kê trường thiếu; `hidden_fields` liệt kê mốc bị
che theo ngày nghiệp vụ. Thời gian lỗi có mã `invalid_timestamp:<field>`.
Thứ tự mốc sai vẫn có nhãn sau khi che mốc tương lai. API không sửa
giá trị nguồn để xử lý các bất thường này.

Đơn `source_type=raw` hiển thị bản chụp nguồn, không suy diễn trạng thái
quá khứ. Đơn `source_type=synthetic` cần tình huống và bản dữ liệu khớp.
Ngày nghiệp vụ lấy từ `Scenario.business_time`; mốc thực tế sau ngày
này bị che, còn ngày dự kiến giao vẫn hiển thị. Trạng thái gắn với mốc
bị che trả null và có mã lý do. Thời gian nguồn thiếu múi giờ dùng giả
định `America/Sao_Paulo`, được ghi trong phản hồi.

Dữ liệu cũ thiếu nguồn trả `source_type=unknown` và nhãn cần xem xét.
Lệnh khởi tạo M0 vẫn ghi SQLite; migration không nhập các đơn hoặc tài
khoản này vào PostgreSQL. Cơ sở dữ liệu PostgreSQL chưa có đơn sẽ trả
danh sách rỗng cho khách có ánh xạ hợp lệ. Kiểm thử M1-04 tự tạo dữ liệu
tổng hợp riêng, không tạo dữ liệu trình diễn trong cơ sở dữ liệu ứng dụng.
