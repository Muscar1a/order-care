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
python -m unittest discover -s tests -v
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

Chưa làm sạch hoặc nhập dữ liệu. M0-07 sẽ chọn dữ liệu theo từng luồng.
Bản kê giữ nguyên các kiểm tra tại thời điểm tải, đồng thời bổ sung giả
định múi giờ. Báo cáo M0-04 đến M0-06 ghi kết quả khảo sát sau đó.

Thư mục này chỉ chứa Olist. Bitext và các nguồn tùy chọn khác trong
`docs/data-research.md` nằm ngoài phạm vi bản tải này.

## Giấy phép

Olist công bố bộ dữ liệu theo
[CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/). Văn bản
chính thức nằm tại `raw/olist/LICENSE-CC-BY-NC-SA-4.0.txt`. Kho mã loại trừ
`data/raw/` qua `.gitignore`.
