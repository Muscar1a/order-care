# Khảo sát dữ liệu Olist — M0-04

Báo cáo được tạo bởi `scripts/profile_olist.py` từ chín CSV gốc.
Phạm vi gồm khóa, quan hệ, trường thiếu và phân bố trạng thái.
Chưa đối chiếu tiền, thứ tự thời gian hoặc điều kiện nghiệp vụ.

Môi trường chạy: Python 3.12.11; chỉ dùng thư viện chuẩn.
Nguồn: [bản kê Olist](../data/olist-manifest.json).
Kết quả có cấu trúc: [tệp JSON](../data/reports/olist-profile.json).

## 1. Cách kiểm tra

- Đọc toàn bộ bản ghi bằng bộ đọc CSV; không đếm dòng văn bản.
- Giữ ID và mã vùng dưới dạng chuỗi, gồm số 0 đầu.
- Ô rỗng hoặc chỉ có khoảng trắng được tính là thiếu; không sửa giá trị.
- Khóa có thành phần thiếu được đếm riêng, không gộp vào khóa trùng.
- Dòng dư do trùng bằng tổng số dòng của nhóm trùng trừ số nhóm.
- Quan hệ được đếm theo dòng con và giá trị khác nhau ở cả hai chiều.
- Đối chiếu nội dung nguồn với bản kê trước và sau khi đọc từng CSV.

## 2. Số dòng và khóa

`customer_id` là khóa của bản ghi khách gắn với đơn.
`customer_unique_id` nhóm các lần mua của cùng khách; lặp là hợp lệ.
`review_id`, cặp đánh giá/đơn và mã đơn trong bảng đánh giá là khóa ứng viên.
Mã vùng địa lý không được giả định là khóa duy nhất. Kiểm tra toàn dòng
địa lý chỉ phát hiện bản ghi giống hệt; không xác định điểm địa lý duy nhất.

| Bảng | Số dòng | Trường kiểm tra | Giá trị đủ khác nhau | Dòng thiếu khóa | Nhóm trùng | Dòng trong nhóm trùng | Dòng dư |
| --- | ---: | --- | ---: | ---: | ---: | ---: | ---: |
| `customers` | 99441 | `customer_id` | 99441 | 0 | 0 | 0 | 0 |
| `customers` | 99441 | `customer_unique_id` | 96096 | 0 | 2997 | 6342 | 3345 |
| `geolocation` | 1000163 | `geolocation_zip_code_prefix` | 19015 | 0 | 17972 | 999120 | 981148 |
| `geolocation` | 1000163 | `geolocation_zip_code_prefix`, `geolocation_lat`, `geolocation_lng`, `geolocation_city`, `geolocation_state` | 738332 | 0 | 128174 | 390005 | 261831 |
| `items` | 112650 | `order_id`, `order_item_id` | 112650 | 0 | 0 | 0 | 0 |
| `payments` | 103886 | `order_id`, `payment_sequential` | 103886 | 0 | 0 | 0 | 0 |
| `reviews` | 99224 | `review_id` | 98410 | 0 | 789 | 1603 | 814 |
| `reviews` | 99224 | `review_id`, `order_id` | 99224 | 0 | 0 | 0 | 0 |
| `reviews` | 99224 | `order_id` | 98673 | 0 | 547 | 1098 | 551 |
| `orders` | 99441 | `order_id` | 99441 | 0 | 0 | 0 | 0 |
| `orders` | 99441 | `customer_id` | 99441 | 0 | 0 | 0 | 0 |
| `products` | 32951 | `product_id` | 32951 | 0 | 0 | 0 | 0 |
| `sellers` | 3095 | `seller_id` | 3095 | 0 | 0 | 0 | 0 |
| `categories` | 71 | `product_category_name` | 71 | 0 | 0 | 0 | 0 |

## 3. Quan hệ

Bảy quan hệ đầu phục vụ nghiệp vụ. Hai quan hệ mã vùng cuối chỉ
kiểm tra độ phủ tham khảo; geolocation nằm ngoài bản đầu.
Giá trị con rỗng được đếm riêng với giá trị không tìm thấy ở bảng cha.

| Trường con → trường cha | Dòng con thiếu giá trị | Dòng con không có cha | Giá trị con không có cha | Giá trị cha chưa được tham chiếu | Giá trị cha lặp |
| --- | ---: | ---: | ---: | ---: | ---: |
| `orders.customer_id` → `customers.customer_id` | 0 | 0 | 0 | 0 | 0 |
| `items.order_id` → `orders.order_id` | 0 | 0 | 0 | 775 | 0 |
| `items.product_id` → `products.product_id` | 0 | 0 | 0 | 0 | 0 |
| `items.seller_id` → `sellers.seller_id` | 0 | 0 | 0 | 0 | 0 |
| `payments.order_id` → `orders.order_id` | 0 | 0 | 0 | 1 | 0 |
| `reviews.order_id` → `orders.order_id` | 0 | 0 | 0 | 768 | 0 |
| `products.product_category_name` → `categories.product_category_name` | 610 | 13 | 2 | 0 | 0 |
| `customers.customer_zip_code_prefix` → `geolocation.geolocation_zip_code_prefix` | 0 | 278 | 157 | 4178 | 17972 |
| `sellers.seller_zip_code_prefix` → `geolocation.geolocation_zip_code_prefix` | 0 | 7 | 7 | 16776 | 17972 |

### 3.1. Đơn thiếu bản ghi liên quan

Thiếu dòng thanh toán không chứng minh khách chưa trả tiền.

| Bảng con | Số đơn không có dòng con | Phân bố trạng thái nguồn |
| --- | ---: | --- |
| `items` | 775 | `canceled`: 164; `created`: 5; `invoiced`: 2; `shipped`: 1; `unavailable`: 603 |
| `payments` | 1 | `delivered`: 1 |
| `reviews` | 768 | `canceled`: 20; `created`: 2; `delivered`: 646; `invoiced`: 5; `processing`: 6; `shipped`: 75; `unavailable`: 14 |

## 4. Khách hàng

| Chỉ số | Giá trị |
| --- | ---: |
| Mã customer_id khác nhau | 99441 |
| Mã customer_unique_id khác nhau | 96096 |
| Mã khách có nhiều bản ghi | 2997 |
| Số bản ghi lớn nhất cho một mã khách | 17 |

## 5. Phân bố trạng thái đơn

Giữ nguyên nhãn nguồn; ánh xạ trạng thái nghiệp vụ thuộc M0-07.

| Trạng thái | Số đơn | Tỷ lệ (%) |
| --- | ---: | ---: |
| `approved` | 2 | 0.002011 |
| `canceled` | 625 | 0.628513 |
| `created` | 5 | 0.005028 |
| `delivered` | 96478 | 97.020344 |
| `invoiced` | 314 | 0.315765 |
| `processing` | 301 | 0.302692 |
| `shipped` | 1107 | 1.113223 |
| `unavailable` | 609 | 0.612423 |

## 6. Trường thiếu

Tỷ lệ tính trên toàn bộ số dòng của từng bảng; gồm cả cột không thiếu.

| Bảng | Cột | Số dòng thiếu | Tỷ lệ (%) |
| --- | --- | ---: | ---: |
| `customers` | `customer_id` | 0 | 0.000000 |
| `customers` | `customer_unique_id` | 0 | 0.000000 |
| `customers` | `customer_zip_code_prefix` | 0 | 0.000000 |
| `customers` | `customer_city` | 0 | 0.000000 |
| `customers` | `customer_state` | 0 | 0.000000 |
| `geolocation` | `geolocation_zip_code_prefix` | 0 | 0.000000 |
| `geolocation` | `geolocation_lat` | 0 | 0.000000 |
| `geolocation` | `geolocation_lng` | 0 | 0.000000 |
| `geolocation` | `geolocation_city` | 0 | 0.000000 |
| `geolocation` | `geolocation_state` | 0 | 0.000000 |
| `items` | `order_id` | 0 | 0.000000 |
| `items` | `order_item_id` | 0 | 0.000000 |
| `items` | `product_id` | 0 | 0.000000 |
| `items` | `seller_id` | 0 | 0.000000 |
| `items` | `shipping_limit_date` | 0 | 0.000000 |
| `items` | `price` | 0 | 0.000000 |
| `items` | `freight_value` | 0 | 0.000000 |
| `payments` | `order_id` | 0 | 0.000000 |
| `payments` | `payment_sequential` | 0 | 0.000000 |
| `payments` | `payment_type` | 0 | 0.000000 |
| `payments` | `payment_installments` | 0 | 0.000000 |
| `payments` | `payment_value` | 0 | 0.000000 |
| `reviews` | `review_id` | 0 | 0.000000 |
| `reviews` | `order_id` | 0 | 0.000000 |
| `reviews` | `review_score` | 0 | 0.000000 |
| `reviews` | `review_comment_title` | 87658 | 88.343546 |
| `reviews` | `review_comment_message` | 58274 | 58.729743 |
| `reviews` | `review_creation_date` | 0 | 0.000000 |
| `reviews` | `review_answer_timestamp` | 0 | 0.000000 |
| `orders` | `order_id` | 0 | 0.000000 |
| `orders` | `customer_id` | 0 | 0.000000 |
| `orders` | `order_status` | 0 | 0.000000 |
| `orders` | `order_purchase_timestamp` | 0 | 0.000000 |
| `orders` | `order_approved_at` | 160 | 0.160899 |
| `orders` | `order_delivered_carrier_date` | 1783 | 1.793023 |
| `orders` | `order_delivered_customer_date` | 2965 | 2.981668 |
| `orders` | `order_estimated_delivery_date` | 0 | 0.000000 |
| `products` | `product_id` | 0 | 0.000000 |
| `products` | `product_category_name` | 610 | 1.851234 |
| `products` | `product_name_lenght` | 610 | 1.851234 |
| `products` | `product_description_lenght` | 610 | 1.851234 |
| `products` | `product_photos_qty` | 610 | 1.851234 |
| `products` | `product_weight_g` | 2 | 0.006070 |
| `products` | `product_length_cm` | 2 | 0.006070 |
| `products` | `product_height_cm` | 2 | 0.006070 |
| `products` | `product_width_cm` | 2 | 0.006070 |
| `sellers` | `seller_id` | 0 | 0.000000 |
| `sellers` | `seller_zip_code_prefix` | 0 | 0.000000 |
| `sellers` | `seller_city` | 0 | 0.000000 |
| `sellers` | `seller_state` | 0 | 0.000000 |
| `categories` | `product_category_name` | 0 | 0.000000 |
| `categories` | `product_category_name_english` | 0 | 0.000000 |

## 7. Điều cần lưu ý cho bước nhập

- Có 775 đơn thiếu dòng hàng và 1 đơn thiếu dòng thanh toán.
- Có 610 sản phẩm thiếu loại và 13 sản phẩm có loại không tìm thấy trong bảng dịch.
- Loại thiếu bản dịch: `pc_gamer`, `portateis_cozinha_e_preparadores_de_alimentos`.
- `review_id` có 789 nhóm lặp; không dùng riêng trường này làm khóa duy nhất.
- Mã vùng có nhiều dòng địa lý. Nối trực tiếp có thể nhân số dòng;
  không suy ra một vị trí duy nhất từ mã vùng.
- Thiếu trường hoặc quan hệ cần quy tắc xử lý ở M0-07 và M0-08;
  báo cáo hiện tại không tự sửa hoặc loại dòng.

## 8. Kiểm tra lại

Chạy từ thư mục dự án:

```powershell
python -m unittest discover -s tests -v
python scripts/profile_olist.py
```

JSON lưu tối đa năm ví dụ cho mỗi nhóm khóa trùng hoặc quan hệ thiếu,
phân bố số bản ghi theo mã khách và trường thiếu theo trạng thái đơn.
Báo cáo không sửa, loại bỏ hoặc cách ly dòng nguồn. Kết quả này chưa
xác nhận dữ liệu đủ điều kiện nhập hoặc tự động hoàn tiền.
