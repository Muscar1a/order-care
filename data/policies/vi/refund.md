# Chính sách hoàn tiền

Mã tài liệu: `refund` | Phiên bản: `DEMO-1.0`

## Hoàn tiền do giao trễ ít nhất 7 ngày (`REF-01`)
Quy tắc tham chiếu: `POL-04` | Băm SHA-256: `580f2b523a3b4fff236aa1c82556982786fe6c6d579faceca56a74c99e70de7f`

Nếu đơn hàng chưa giao và ngày nghiệp vụ trễ từ ít nhất 7 ngày trở lên so với ngày hẹn giao, khách hàng đủ điều kiện gửi đề nghị hoàn tiền toàn đơn 100% số tiền đã thanh toán (tính bằng centavo). Đề nghị này bắt buộc phải qua người duyệt phê duyệt.

## Hoàn tiền cho đơn hàng đã hủy (`REF-02`)
Quy tắc tham chiếu: `POL-07` | Băm SHA-256: `90ebaf7b330463ab62fe93af8791b46cd3237d132ddd14e1223efde72af0210d`

Đơn hàng đã hủy có ghi nhận thanh toán hợp lệ đủ điều kiện gửi đề nghị hoàn tiền toàn đơn và chuyển cho người duyệt xử lý.

## Đơn đã giao không tự động hoàn tiền (`REF-03`)
Quy tắc tham chiếu: `POL-02` | Băm SHA-256: `23d1690564627495a731f9004ef93d6bc2f9597f6f4004b5aaae867e2c4802ec`

Đơn hàng đã giao thành công không được tự động tạo đề nghị hoàn tiền, kể cả khi trong lịch sử đơn hàng từng bị giao trễ trước khi tới tay khách.

## Chặn hoàn tiền vượt trần và hoàn lần hai (`REF-04`)
Quy tắc tham chiếu: `POL-11` | Băm SHA-256: `b7fe3d70806f348a614f8f23262f5b98daba640ae36253da44c60e5c3e064296`

Tổng số tiền hoàn mô phỏng và các khoản đang giữ chỗ không được vượt quá tổng thanh toán đã đối chiếu. Một đơn hàng đã hoàn tiền thành công sẽ không thể nhận thêm đề nghị hoàn tiền.
