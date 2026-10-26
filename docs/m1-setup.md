# Khởi tạo và kiểm tra M1-01–M1-03

Phạm vi hiện có gồm cấu trúc PostgreSQL, dịch vụ xác thực và ba API hội
thoại. Chưa có giao diện, API đăng nhập, tác tử, duyệt hoặc thực thi tiền.
M1-04 và các mốc sau tiếp tục theo [checklist](checklist.md).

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

Lượt ngày 26/10/2026 đạt 113 ca cùng 39 kiểm tra con, không có ca bỏ qua.
Các ca M1 kiểm tra quyền, phiên hết hạn/thu hồi, mã chống giả mạo, gửi lại,
hai yêu cầu đồng thời, đọc lịch sử bằng phiên mới và lỗi trước commit.
Các ca migration kiểm tra dữ liệu cũ, nguồn thiếu, khóa ngoại lỗi và
thứ tự trùng. API còn qua kiểm tra HTTP với Uvicorn thật: tạo hội thoại,
gửi tin, gửi lại và đọc lịch sử trên PostgreSQL. Máy chủ thử và schema tạm
đã được dọn sau kiểm tra. Những ca này không thay nghiệm thu toàn ứng dụng M4.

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
