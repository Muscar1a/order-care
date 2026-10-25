# Đối chiếu tiền Olist — M0-05

Báo cáo do `scripts/reconcile_olist.py` tạo từ ba CSV gốc: đơn,
dòng hàng và thành phần thanh toán. Không sửa dữ liệu hoặc làm tròn sai lệch.
Nguồn và giấy phép: [bản kê Olist](../data/olist-manifest.json).

Môi trường: Python 3.11.9; chỉ dùng thư viện chuẩn.
Chi tiết: [JSON tổng hợp](../data/reports/olist-money-summary.json) và
[CSV từng đơn](../data/reports/olist-money-orders.csv).

## 1. Quy tắc đối chiếu

- Chuyển chuỗi tiền sang số nguyên centavo chính xác; 100 centavo = 1 BRL.
- Cộng riêng `price` và `freight_value` theo đơn trong bảng dòng hàng.
- Cộng riêng `payment_value` theo đơn trong bảng thanh toán.
- Không nhân số tiền với `payment_installments`; không nối hai bảng con trước khi cộng.
- Sai lệch = tổng thanh toán − tổng giá mặt hàng − tổng phí vận chuyển.
- Mọi sai lệch khác 0 đều cần xem xét theo PRD; không có ngưỡng bỏ qua.
- Thiếu bảng con hoặc tiền không hợp lệ tạo tổng chưa xác định, không thay bằng 0.

CSV dùng đơn vị centavo. Ô tổng hoặc sai lệch rỗng có nghĩa chưa xác định.
Mã đơn giữ kiểu chuỗi; các nhóm kết quả dùng mã ở cột `reconciliation`.

## 2. Kết quả theo đơn

| Nhóm | Mã trong CSV | Số đơn |
| --- | --- | ---: |
| Khớp chính xác | `matched` | 98089 |
| Lệch tiền | `mismatched` | 576 |
| Thiếu dòng hàng | `missing_items` | 775 |
| Thiếu thanh toán | `missing_payments` | 1 |
| Thiếu cả hai bảng con | `missing_both` | 0 |
| Tiền không hợp lệ | `invalid_amounts` | 0 |
| Tổng | | 99441 |

Các nhóm trên loại trừ nhau. Khớp tiền chỉ xác nhận số học; chưa xác nhận
phương thức thanh toán, thời gian hoặc điều kiện hủy/hoàn tiền.

### 2.1. Phân bố theo trạng thái nguồn

| Nhóm | Trạng thái | Số đơn |
| --- | --- | ---: |
| Khớp chính xác | `approved` | 2 |
| Khớp chính xác | `canceled` | 459 |
| Khớp chính xác | `delivered` | 95908 |
| Khớp chính xác | `invoiced` | 311 |
| Khớp chính xác | `processing` | 301 |
| Khớp chính xác | `shipped` | 1102 |
| Khớp chính xác | `unavailable` | 6 |
| Lệch tiền | `canceled` | 2 |
| Lệch tiền | `delivered` | 569 |
| Lệch tiền | `invoiced` | 1 |
| Lệch tiền | `shipped` | 4 |
| Thiếu dòng hàng | `canceled` | 164 |
| Thiếu dòng hàng | `created` | 5 |
| Thiếu dòng hàng | `invoiced` | 2 |
| Thiếu dòng hàng | `shipped` | 1 |
| Thiếu dòng hàng | `unavailable` | 603 |
| Thiếu thanh toán | `delivered` | 1 |

## 3. Mức sai lệch

| Độ lớn sai lệch | Số đơn |
| --- | ---: |
| 1 centavo | 273 |
| 2–100 centavo | 54 |
| Trên 100 centavo | 249 |

Tổng trên nhóm có đủ hai bảng con và tiền hợp lệ:

| Chỉ số | BRL |
| --- | ---: |
| Giá mặt hàng cộng phí | 15.843.409,78 |
| Thanh toán | 15.846.280,17 |
| Sai lệch ròng | 2.870,39 |

Sai lệch ròng không thay cho kiểm tra từng đơn; chênh lệch trái dấu có thể bù nhau.

### 3.1. Mười sai lệch lớn nhất

| Mã đơn | Trạng thái | Mặt hàng và phí (BRL) | Thanh toán (BRL) | Lệch (BRL) |
| --- | --- | ---: | ---: | ---: |
| `ce6d150fb29ada17d2082f4847107665` | `delivered` | 1.403,66 | 1.586,47 | 182,81 |
| `6e5fe7366a2e1bfbf3257dba0af1267f` | `delivered` | 287,91 | 406,92 | 119,01 |
| `70b742795bc441e94a44a084b6d9ce7a` | `delivered` | 466,93 | 578,82 | 111,89 |
| `996c7e73600ad3723e8627ab7bef81e4` | `delivered` | 587,90 | 664,43 | 76,53 |
| `70b7e94ea46d3e8b5bc12a50186edaf0` | `delivered` | 213,15 | 274,84 | 61,69 |
| `bc2c82b0ef78d2252b6176d1972db7c9` | `delivered` | 242,01 | 303,02 | 61,01 |
| `af9ffff2ce6b3defd34fd4c78857a379` | `delivered` | 413,17 | 466,97 | 53,80 |
| `262118ce178bb3e4590a3adcf6d62e6b` | `delivered` | 177,74 | 126,12 | -51,62 |
| `bfdb5bbb06458d600a33d61f5f287472` | `delivered` | 348,93 | 394,36 | 45,43 |
| `8d9c0dc8d5a2ce804f6b925d8f8e6c1d` | `delivered` | 254,45 | 293,89 | 39,44 |

## 4. Trường tiền và thanh toán

| Trường | Số dòng | Dòng bằng 0 | Dòng âm | Dòng không hợp lệ | Tổng tiền hợp lệ (BRL) |
| --- | ---: | ---: | ---: | ---: | ---: |
| `price` | 112650 | 0 | 0 | 0 | 13.591.643,70 |
| `freight_value` | 112650 | 383 | 0 | 0 | 2.251.909,54 |
| `payment_value` | 103886 | 9 | 0 | 0 | 16.008.872,12 |

Số âm nằm trong số không hợp lệ. Tổng chỉ gồm các giá trị hợp lệ;
không coi tổng từng phần là tổng đầy đủ nếu có giá trị không hợp lệ.

| Phương thức nguồn | Số dòng | Số đơn | Tiền hợp lệ (BRL) | Dòng bằng 0 | Số kỳ thiếu, sai định dạng hoặc dưới 1 |
| --- | ---: | ---: | ---: | ---: | ---: |
| `boleto` | 19784 | 19784 | 2.869.361,27 | 0 | 0 |
| `credit_card` | 76795 | 76505 | 12.542.084,19 | 0 | 2 |
| `debit_card` | 1529 | 1528 | 217.989,79 | 0 | 0 |
| `not_defined` | 3 | 3 | 0,00 | 3 | 0 |
| `voucher` | 5775 | 3866 | 379.436,87 | 6 | 0 |

Một đơn có thể dùng nhiều phương thức; không cộng cột số đơn để tính khách hoặc đơn duy nhất.
Có 2961 đơn có nhiều thành phần thanh toán;
275 đơn có đồng thời nhiều dòng hàng và nhiều thành phần thanh toán.

Giá trị bằng 0 hoặc số kỳ dưới 1 được ghi riêng. Báo cáo không tự suy ra
khách chưa trả tiền hoặc phương thức đủ điều kiện hoàn. Nguyên nhân lệch
chưa được xác nhận; không gán chênh lệch cho lãi, giảm giá hay lỗi làm tròn.

## 5. Chạy lại và giới hạn

Chạy từ thư mục dự án:

```powershell
python -m unittest discover -s tests -v
python scripts/reconcile_olist.py
```

Tập lệnh kiểm tra nội dung, tiêu đề và số dòng với bản kê trước khi xuất
kết quả. Dòng con trùng khóa hoặc không thuộc đơn nào làm lệnh dừng rõ lỗi.
M0-06 tiếp tục kiểm tra thời gian; M0-07 xác định dữ liệu dùng được theo luồng.
Báo cáo này chưa thực hiện nhập dữ liệu, sửa số tiền hoặc giao dịch hoàn tiền.
