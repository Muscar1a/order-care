# Chính sách duyệt và thời hạn xử lý

Mã tài liệu: `approval_and_processing` | Phiên bản: `DEMO-1.0`

## Thời hạn xác nhận khách và thời hạn duyệt (`APP-01`)
Quy tắc tham chiếu: `POL-04` | Băm SHA-256: `ade606ba526d3020bdb1100e5cb273182a6c6e7cb9fd95e4e542bedb9f904eb1`

Mã xác nhận của khách hàng có hiệu lực trong 15 phút theo đồng hồ máy chủ UTC. Đề nghị chờ duyệt của nhân viên có thời hạn tối đa 24 giờ. Quá các thời hạn trên, đề nghị sẽ tự động hết hạn.

## Nguyên tắc một đề nghị hoạt động duy nhất (`APP-02`)
Quy tắc tham chiếu: `POL-10` | Băm SHA-256: `e3b13c2853d8aae23a1c0c528a434a4c3457d2b966af8129c03ce4aa816b49c0`

Trên mỗi đơn hàng, chỉ duy nhất một đề nghị nhạy cảm (hủy hoặc hoàn) được phép ở trạng thái hoạt động tại một thời điểm để ngăn chặn tranh chấp và xung đột cạnh tranh.

## Quy định đối với quyết định của người duyệt (`APP-03`)
Quy tắc tham chiếu: `POL-04` | Băm SHA-256: `e3556ecf1b4edf9132dfe722516be6810d9cf967038b8425885cc790967b8805`

Người duyệt bắt buộc phải nhập lý do khi chấp thuận hoặc từ chối đề nghị. Người duyệt không có quyền sửa đổi tùy ý số tiền hoàn đã được tính toán bởi máy chủ.
