# Order Care

Order Care là dự án trợ lý hỗ trợ đơn hàng qua hội thoại, có nguồn chính sách
và người duyệt thao tác hủy hoặc hoàn tiền. Bản đầu dùng Olist cho nghiên cứu
phi thương mại. Mọi giao dịch tiền đều mô phỏng.

## Trạng thái hiện tại

M0 cung cấp dữ liệu nhập, chính sách DEMO-1, tài khoản mẫu, 43 tình huống,
12 hồ sơ mẫu và đặc tả ca đánh giá. Chưa có ứng dụng, API, tác tử hoặc giao
diện. Các phần này thuộc M1–M4 trong [danh sách kiểm tra](docs/checklist.md).

SQLite hiện lưu dữ liệu chuẩn bị cho M0. Thiết kế ứng dụng từ M1 dùng
PostgreSQL theo [thiết kế kỹ thuật](docs/technical-design.md).

## Khởi tạo M0 bằng dữ liệu cố định

Yêu cầu Python 3.11 và uv. Chạy từ thư mục dự án trên PowerShell:

```powershell
uv venv --python 3.11
uv pip install -r requirements.txt
.\.venv\Scripts\python.exe -X utf8 scripts/init_fixtures.py
.\.venv\Scripts\python.exe -X utf8 scripts/build_evaluation_sets.py
.\.venv\Scripts\python.exe -X utf8 scripts/verify_dataset_split.py
.\.venv\Scripts\python.exe -m pytest -q
```

Các lệnh không cần Kaggle, Olist raw hoặc khóa mô hình. Lệnh khởi tạo tạo
`data/processed/fixtures_dataset.db`, `data/processed/order_care_demo.db`,
chính sách và tài khoản mẫu. Chạy lại lệnh này thay dữ liệu mẫu đã sinh.
Kiểm thử có thao tác ghi dùng thư mục tạm. Kiểm thử tích hợp Olist bỏ qua
nếu thiếu dữ liệu nguồn hoặc bản nhập; pytest báo rõ số ca bỏ qua.

Tài khoản gồm `customer_1` đến `customer_4`, `agent_1`, `approver_1` và
`operator_1`. Mật khẩu mẫu nằm trong `data/demo/accounts.json`. Đây là dữ
liệu chuẩn bị; chưa có màn hình đăng nhập hoặc phiên xác thực.

## Nhập lại Olist

Cung cấp đủ tệp gốc theo `data/olist-manifest.json` trước khi chạy:

```powershell
.\.venv\Scripts\python.exe -X utf8 scripts/ingest_dataset.py
```

Lệnh kiểm tra mã băm nguồn, tạo bản nhập tạm và cách ly dòng lỗi. Dòng hàng
tham chiếu sản phẩm bị cách ly cũng vào cách ly. Bản nhập lỗi không thay cơ
sở dữ liệu cũ. Báo cáo nằm tại `data/reports/ingest-summary.json`.

Lệnh `scripts/export_fixtures.py` trích lại 60 đơn từ bản nhập hợp lệ.
Chỉ chạy khi chủ động cập nhật fixtures; sau đó chạy lại lệnh khởi tạo M0.

## Bộ ca đánh giá

Bộ phát triển có 105 ca, gồm 20 ca nhanh. Bộ nghiệm thu có 200 ca với 140 ca
Việt và 60 ca Anh. Mỗi ca có dữ liệu đầu riêng, bước khách/người duyệt, lỗi
giả lập và kết quả mong đợi. M0 kiểm tra đặc tả; chưa chạy tác tử hoặc ứng dụng.

Lệnh sinh giữ nguyên bản khóa nếu nội dung không đổi. Khi chủ động sửa đặc
tả nghiệm thu, kiểm tra diff trước khi khóa lại:

```powershell
.\.venv\Scripts\python.exe -X utf8 scripts/build_evaluation_sets.py --relock
```

Không sửa đáp án chỉ để khớp kết quả ứng dụng. [Hợp đồng bộ ca](docs/evaluation-data.md)
giải thích cấu trúc và cách phân tách.

## Tài liệu dự án

- [Mô tả dự án](docs/brief.md).
- [Yêu cầu sản phẩm](docs/prd.md).
- [Tiến độ và bằng chứng](docs/checklist.md).
- [Thiết kế kỹ thuật](docs/technical-design.md).
- [Nguồn và cấu trúc dữ liệu](data/README.md).
- [Nghiên cứu dữ liệu](docs/data-research.md).

Olist dùng giấy phép CC BY-NC-SA 4.0 theo bản kê nguồn.
`data/raw/` không thuộc phần mã được công bố.
