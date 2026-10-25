# Khảo sát thời gian Olist — M0-06

Báo cáo do `scripts/audit_olist_time.py` tạo từ CSV đơn, dòng hàng và đánh giá.
Nguồn: [bản kê Olist](../data/olist-manifest.json).
Chi tiết: [JSON tổng hợp](../data/reports/olist-time-summary.json) và
[CSV các điểm cần xem xét](../data/reports/olist-time-issues.csv).

Môi trường: Python 3.11.9; chỉ dùng thư viện chuẩn.

## 1. Giả định và phạm vi

- Nguồn ghi `YYYY-MM-DD HH:MM:SS`, không ghi độ lệch UTC.
- Giả định `America/Sao_Paulo` theo PRD; múi giờ nguồn chưa được xác nhận.
- Giữ nguyên chuỗi nguồn; không gán độ lệch cố định hoặc chuyển sang UTC.
- Thứ tự mốc so theo giờ ghi ở nguồn; kết quả là điểm cần xem xét.
- Ngày hẹn xét theo ngày địa phương: giao trong cùng ngày hẹn vẫn đúng hẹn.
- Không dùng đồng hồ máy chủ để xét đơn lịch sử chưa giao là trễ.
- Không suy ra trạng thái quá khứ hoặc quyền hoàn tiền từ giao trễ đã xảy ra.

Các mốc bằng nhau không bị tính là đảo thứ tự. Nếu một mốc thiếu hoặc sai
định dạng, cặp đó không được so; không thay giá trị thiếu bằng ngày khác.

## 2. Trường thời gian

| Bảng.cột | Số dòng | Hợp lệ | Thiếu | Không đọc được | Sớm nhất | Muộn nhất |
| --- | ---: | ---: | ---: | ---: | --- | --- |
| `orders.order_purchase_timestamp` | 99441 | 99441 | 0 | 0 | 2016-09-04 21:15:19 | 2018-10-17 17:30:18 |
| `orders.order_approved_at` | 99441 | 99281 | 160 | 0 | 2016-09-15 12:16:38 | 2018-09-03 17:40:06 |
| `orders.order_delivered_carrier_date` | 99441 | 97658 | 1783 | 0 | 2016-10-08 10:34:01 | 2018-09-11 19:48:28 |
| `orders.order_delivered_customer_date` | 99441 | 96476 | 2965 | 0 | 2016-10-11 13:46:32 | 2018-10-17 13:22:46 |
| `orders.order_estimated_delivery_date` | 99441 | 99441 | 0 | 0 | 2016-09-30 00:00:00 | 2018-11-12 00:00:00 |
| `items.shipping_limit_date` | 112650 | 112650 | 0 | 0 | 2016-09-19 00:15:34 | 2020-04-09 22:35:08 |
| `reviews.review_creation_date` | 99224 | 99224 | 0 | 0 | 2016-10-02 00:00:00 | 2018-08-31 00:00:00 |
| `reviews.review_answer_timestamp` | 99224 | 99224 | 0 | 0 | 2016-10-07 18:32:28 | 2018-10-29 12:27:35 |

## 3. Thứ tự mốc và nhãn trạng thái

| Mã kiểm tra cặp mốc | Số dòng đủ hai mốc hợp lệ | Số dòng đảo thứ tự |
| --- | ---: | ---: |
| `approved_before_purchase` | 99281 | 0 |
| `carrier_before_approved` | 97644 | 1359 |
| `carrier_before_purchase` | 97658 | 166 |
| `delivered_before_approved` | 96462 | 61 |
| `delivered_before_carrier` | 96475 | 23 |
| `delivered_before_purchase` | 96476 | 0 |
| `estimated_date_before_purchase_date` | 99441 | 0 |
| `review_answer_before_creation` | 99224 | 0 |
| `review_creation_before_purchase` | 99224 | 74 |
| `shipping_limit_before_approved` | 112635 | 127 |
| `shipping_limit_before_purchase` | 112650 | 0 |

Mã chứa `before` có nghĩa mốc đứng trước trong tên xuất hiện sớm hơn
mốc đứng sau. Ví dụ `carrier_before_approved` là bàn giao trước duyệt.
Hai mã `shipping_limit` và các mã `review` đếm dòng con, không phải đơn duy nhất.

### 3.1. Trường bắt buộc thiếu hoặc nhãn khác mốc giao

| Mã | Số dòng | Số đơn khác nhau |
| --- | ---: | ---: |
| `missing_required_order_approved_at` | 14 | 14 |
| `missing_required_order_delivered_carrier_date` | 2 | 2 |
| `missing_required_order_delivered_customer_date` | 8 | 8 |
| `non_delivered_with_delivery_timestamp` | 6 | 6 |

Có 1411 đơn có điểm cần xem xét trong bảng đơn;
1496 đơn nếu tính cả dòng hàng và đánh giá.
CSV có 1840 dòng nhận xét; một đơn có thể xuất hiện nhiều lần.

Các đơn mang nhãn `delivered` được kiểm tra đủ năm mốc đơn. Các nhãn
khác chỉ yêu cầu ngày mua và ngày hẹn tại bước khảo sát này. Thiếu mốc
duyệt hoặc giao ở đơn chưa hoàn tất được thống kê, không tự kết luận lỗi.
Mốc giao hiện có với nhãn khác `delivered` được giữ cùng nhãn nguồn.
Chưa xác nhận nguyên nhân bất nhất; không sửa nhãn hay ngày theo suy đoán.

## 4. Giao sớm, đúng ngày và trễ theo mốc nguồn

| Nhóm | Số bản ghi đơn |
| --- | ---: |
| Sớm hơn ngày hẹn | 88649 |
| Trong ngày hẹn | 1292 |
| Sau ngày hẹn | 6535 |
| Thiếu hoặc sai mốc để so | 2965 |

### 4.1. Phân bố theo nhãn trạng thái cuối

| Nhãn nguồn | Sớm | Đúng ngày | Trễ | Chưa đủ mốc |
| --- | ---: | ---: | ---: | ---: |
| `approved` | 0 | 0 | 0 | 2 |
| `canceled` | 5 | 0 | 1 | 619 |
| `created` | 0 | 0 | 0 | 5 |
| `delivered` | 88644 | 1292 | 6534 | 8 |
| `invoiced` | 0 | 0 | 0 | 314 |
| `processing` | 0 | 0 | 0 | 301 |
| `shipped` | 0 | 0 | 0 | 1107 |
| `unavailable` | 0 | 0 | 0 | 609 |

Có 3346 bản ghi giao ít nhất bảy ngày sau ngày hẹn.
Độ trễ là chênh lệch ngày giao và ngày hẹn, không phải số khoảng 24 giờ.
Nhóm này có thể đồng thời có mốc khác cần xem xét. Nó không phải nhóm
đang chờ giao hoặc đủ điều kiện hoàn tiền theo POL-04.

## 5. Các hạn bàn giao xa ngày mua nhất

| Mã bản ghi dòng hàng | Ngày mua nguồn | Hạn bàn giao nguồn | Chênh lệch ngày |
| --- | --- | --- | ---: |
| `13bdf405f961a6deec817d817f5c6624/1` | 2017-03-16 02:30:51 | 2020-02-05 03:30:51 | 1056 |
| `9c94a4ea2f7876660fa6f1b59b69c8e6/1` | 2017-03-14 19:23:22 | 2020-02-03 20:23:22 | 1056 |
| `c2bb89b5c1dd978d507284be78a04cb2/1` | 2017-05-23 22:28:36 | 2020-04-09 22:35:08 | 1052 |
| `c2bb89b5c1dd978d507284be78a04cb2/2` | 2017-05-23 22:28:36 | 2020-04-09 22:35:08 | 1052 |
| `69d126e78947276280838ee9361f5505/1` | 2017-03-30 15:23:23 | 2017-08-25 15:32:11 | 148 |

Đây là các giá trị lớn nhất quan sát được, không phải kết luận về lỗi.
Chưa có quy tắc thời hạn bàn giao để tự sửa hoặc loại các bản ghi này.

## 6. Chạy lại và giới hạn

Chạy từ thư mục dự án:

```powershell
python -m pytest -q
python scripts/audit_olist_time.py
```

CSV giữ mã bản ghi, thứ tự bản ghi dữ liệu từ 1, mã đơn, nhãn nguồn và
hai giá trị nguồn được so. JSON giữ số dòng thiếu theo nhãn và số ngày trễ.
Các giá trị `minimum` và `maximum` chỉ tính trên mốc đọc được.
Báo cáo M0-07 phân loại ứng viên theo trạng thái và số học tiền.
Các kiểm tra thời gian ở đây vẫn áp dụng trước khi chọn dữ liệu.
Báo cáo này không cách ly, nhập hoặc sửa dòng nguồn.
