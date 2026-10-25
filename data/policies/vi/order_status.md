# Chính sách trạng thái đơn hàng

Mã tài liệu: `order_status` | Phiên bản: `DEMO-1.0`

## Ý nghĩa các trạng thái chuẩn hóa (`STAT-01`)
Quy tắc tham chiếu: `POL-02` | Băm SHA-256: `46e4fd2aed7e14847a0504409c35d5a80b31246ebfd484837bac00a58dd2b0ed`

Hệ thống chuẩn hóa đơn hàng thành các trạng thái: created (vừa tạo), approved (đã duyệt thanh toán), invoiced (đã xuất hóa đơn), processing (đang đóng gói), shipped (đã bàn giao vận chuyển), delivered (đã giao thành công), canceled (đã hủy) và unavailable (hàng không khả dụng).

## Dữ liệu thiếu và giới hạn thông tin vận chuyển (`STAT-02`)
Quy tắc tham chiếu: `POL-09` | Băm SHA-256: `06558a2f5d760c42606fd090884ba9007f35b0ece3753e4adc5b620fa95214af`

Đơn hàng có trạng thái unavailable hoặc thiếu thông tin thanh toán, thiếu dòng hàng sẽ không thể thực hiện các thao tác tự phục vụ mà phải chuyển nhân viên vận hành kiểm tra theo quy trình nội bộ.
