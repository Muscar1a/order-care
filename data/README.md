# Dữ liệu Olist

Nguồn:
[Bộ dữ liệu thương mại điện tử Brazil của Olist](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce). Ngày tải: 25/10/2026 (Asia/Bangkok). Thông tin mô tả trên Kaggle ghi phiên bản
hiện tại là 2, cập nhật lần cuối vào ngày 01/10/2021. Mã SHA-256 của tệp nén
trong `olist-manifest.json` xác định chính xác bản tải.

## Tệp dữ liệu

`raw/olist/` chứa tệp nén gốc, đủ chín tệp CSV, thông tin mô tả nguồn và văn bản
giấy phép chính thức. Các tệp CSV nguồn giữ nguyên nội dung. Tệp nén có kích
thước 44.717.580 byte; tổng kích thước các tệp CSV là 126.186.995 byte.

| Tệp CSV | Số dòng dữ liệu |
| --- | ---: |
| `olist_orders_dataset.csv` | 99.441 |
| `olist_customers_dataset.csv` | 99.441 |
| `olist_order_items_dataset.csv` | 112.650 |
| `olist_order_payments_dataset.csv` | 103.886 |
| `olist_order_reviews_dataset.csv` | 99.224 |
| `olist_products_dataset.csv` | 32.951 |
| `olist_sellers_dataset.csv` | 3.095 |
| `olist_geolocation_dataset.csv` | 1.000.163 |
| `product_category_name_translation.csv` | 71 |

`olist-manifest.json` ghi URL nguồn, phiên bản thông tin mô tả, thời điểm tải,
kích thước tệp, mã SHA-256, tên cột và số dòng. Các khóa, tên cột và mã kỹ thuật
trong bản kê giữ nguyên để đối chiếu với nguồn.

## Kiểm tra và phạm vi

Tệp nén đạt kiểm tra toàn vẹn ZIP. Cả chín tệp CSV đều đọc được bằng UTF-8 với
số cột nhất quán. Tổng kích thước khớp thông tin mô tả nguồn. Số dòng không tính
dòng tiêu đề và có tính đến văn bản trong dấu nháy chứa nhiều dòng.

Khảo sát M0-04 kiểm tra khóa, quan hệ, trường thiếu và phân bố trạng thái
trên đủ chín CSV. Kết quả nằm trong [báo cáo](../docs/data-profile.md) và
[tệp JSON](reports/olist-profile.json). Tập lệnh
`scripts/profile_olist.py` tạo cả hai tệp từ dữ liệu gốc; chỉ dùng thư viện
chuẩn Python. Chạy từ thư mục dự án:

```powershell
python -m pytest -q
python scripts/profile_olist.py
```

M0-05 đối chiếu tiền cho toàn bộ 99.441 đơn bằng số nguyên centavo. Có
[báo cáo tiền](../docs/data-money.md), [JSON tổng hợp](reports/olist-money-summary.json)
và [CSV từng đơn](reports/olist-money-orders.csv). CSV giữ cả đơn khớp,
đơn lệch và đơn thiếu dữ liệu. Ô tổng hoặc sai lệch rỗng có nghĩa chưa xác
định; không mặc định bằng 0. Chạy lại bằng:

```powershell
python scripts/reconcile_olist.py
```

M0-06 kiểm tra tám trường thời gian và 11 cặp mốc trên bảng đơn, dòng hàng
và đánh giá. Có [báo cáo thời gian](../docs/data-time.md),
[JSON tổng hợp](reports/olist-time-summary.json) và
[CSV các điểm cần xem xét](reports/olist-time-issues.csv). Giả định múi giờ
`America/Sao_Paulo` được ghi tại `csv_time_assumption` trong bản kê. Giả định
này chưa được nguồn xác nhận; báo cáo không chuyển dữ liệu sang UTC. Chạy lại:

```powershell
python scripts/audit_olist_time.py
```

M0-07 có [báo cáo ứng viên theo luồng](../docs/data-flows.md).
Bước nhập tạo `processed/base_dataset.db` với 548.509 dòng hợp lệ và 2.250
dòng cách ly: 623 sản phẩm và 1.627 dòng hàng liên quan. Báo cáo nguồn vẫn
giữ số liệu trước cách ly. Không dùng số liệu nguồn để khẳng định một đơn
trong bản nhập đủ điều kiện hành động.

Thư mục còn có `fixtures/`, `rules/`, `policies/`, `demo/` và `eval/` cho M0.
`processed/fixtures_dataset.db` chứa 60 đơn nguồn trích xuất.
`processed/order_care_demo.db` chứa bản tình huống và hồ sơ mẫu riêng.
Mỗi tình huống trong `demo/scenarios.json` có `initial_order`, `initial_items`
và `initial_payments` tổng hợp khớp nhau. Dùng các dòng này cho tình huống;
không ghép tổng tiền đã biến đổi với dòng hàng hoặc thanh toán Olist gốc.
Chính sách DEMO-1 áp dụng cho ngày nghiệp vụ 2016–2018. Phiên, xác nhận và
duyệt dùng giờ máy chủ UTC riêng.

[Hướng dẫn khởi tạo](../docs/m0-setup.md) có lệnh chạy không cần Olist raw.
Các lệnh sinh dữ liệu thay bản mẫu trong `processed/`, `demo/` và `policies/`.
Bộ ca đánh giá giữ dữ liệu đầu riêng theo từng ca; nó không phụ thuộc ID trong
60 đơn fixtures. Bản khóa nghiệm thu chỉ đổi qua `--relock` sau kiểm tra thay
đổi đặc tả. Bitext vẫn nằm ngoài bản dữ liệu này.

## Giấy phép

Olist công bố bộ dữ liệu theo
[CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/). Văn bản
chính thức nằm tại `raw/olist/LICENSE-CC-BY-NC-SA-4.0.txt`. Kho mã loại trừ
`data/raw/` qua `.gitignore`.
