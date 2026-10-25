# Chính sách hủy đơn hàng

Mã tài liệu: `cancellation` | Phiên bản: `DEMO-1.0`

## Điều kiện hủy đơn tự phục vụ (`CANC-01`)
Quy tắc tham chiếu: `POL-05` | Băm SHA-256: `277fa64b1d94a7bc1ffe9dc7833c071b994f5240de260370654a8edd70cf518b`

Khách hàng được gửi đề nghị hủy đơn khi đơn hàng đang ở trạng thái created, approved hoặc processing và chưa bàn giao cho đơn vị vận chuyển, đồng thời dữ liệu tiền đã đối chiếu khớp. Mọi đề nghị hủy cần khách xác nhận và người duyệt phê duyệt trước khi thực thi mô phỏng.

## Đơn hàng đã bàn giao vận chuyển (`CANC-02`)
Quy tắc tham chiếu: `POL-06` | Băm SHA-256: `a5d4071dd0a7258a712e4b2ec4ee42eee40ed74576645c9cf66e19051af04950`

Khi đơn hàng đã bàn giao cho đơn vị vận chuyển (shipped) hoặc đã giao (delivered), tính năng tự hủy bị khóa. Khách hàng cần chờ nhận hàng để thực hiện quy trình trả hàng hoặc liên hệ nhân viên.
