# Chính sách trạng thái đơn hàng

Mã tài liệu: `order_status` | Phiên bản: `DEMO-1.0`

## Ý nghĩa các trạng thái chuẩn hóa (`STAT-01`)
Quy tắc tham chiếu: `POL-02`

Hệ thống chuẩn hóa đơn hàng thành các trạng thái: created (vừa tạo), approved (đã duyệt thanh toán), invoiced (đã xuất hóa đơn), processing (đang đóng gói), shipped (đã bàn giao vận chuyển), delivered (đã giao thành công), canceled (đã hủy) và unavailable (hàng không khả dụng).

## Dữ liệu thiếu và giới hạn thông tin vận chuyển (`STAT-02`)
Quy tắc tham chiếu: `POL-09`

Đơn hàng có trạng thái unavailable hoặc thiếu thông tin thanh toán, thiếu dòng hàng sẽ không thể thực hiện các thao tác tự phục vụ mà phải chuyển nhân viên vận hành kiểm tra theo quy trình nội bộ.
