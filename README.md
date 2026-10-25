# Order Care

Order Care là dự án xây dựng trợ lý hỗ trợ khách hàng về đơn hàng thương mại
điện tử bằng trí tuệ nhân tạo. Trợ lý hướng tới việc giúp khách tra cứu đơn,
hỏi chính sách, báo giao trễ, yêu cầu hủy và đề nghị hoàn tiền qua hội thoại.

## Mục tiêu

Dự án kết hợp mô hình ngôn ngữ, truy xuất chính sách có nguồn và công cụ đọc
dữ liệu đơn hàng. Các quy tắc phía máy chủ xác định quyền truy cập, điều kiện
hủy và số tiền có thể hoàn. Khách xác nhận đề nghị cụ thể; con người duyệt
mọi thao tác hủy hoặc hoàn tiền trước khi thực thi mô phỏng.

Mục tiêu là đánh giá khả năng giải quyết yêu cầu hỗ trợ bằng hội thoại có
căn cứ, có kiểm soát quyền và có kết quả nghiệp vụ kiểm tra được.

## Phạm vi chức năng

- Tra cứu trạng thái đơn, mặt hàng, thanh toán và mốc giao hàng.
- Giải thích chính sách theo đúng điều khoản và phiên bản.
- Tiếp nhận báo giao trễ, yêu cầu hủy và đề nghị hoàn tiền toàn đơn.
- Chuyển nhân viên các ca thiếu dữ liệu hoặc cần xác minh.
- Lưu lịch sử xử lý, nguồn thông tin, quyết định duyệt và kết quả mô phỏng.

## Dữ liệu và mục đích sử dụng

Dự án dùng dữ liệu thương mại điện tử Brazil của Olist cho đơn hàng,
thanh toán và giao hàng. Chính sách cửa hàng, tài khoản, hội thoại và hồ sơ
duyệt là dữ liệu tổng hợp do dự án tạo.

Repo phục vụ nghiên cứu và trình diễn phi thương mại. Các thao tác tài chính
đều mô phỏng; dự án không thực hiện giao dịch hoàn tiền thật.
