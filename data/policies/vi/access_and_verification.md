# Chính sách quyền truy cập và xác minh

Mã tài liệu: `access_and_verification` | Phiên bản: `DEMO-1.0`

## Xác thực danh tính chủ sở hữu đơn hàng (`ACC-01`)
Quy tắc tham chiếu: `POL-01` | Băm SHA-256: `5d0bdba9375cb8b751ae0b7a9c9c0757761ea4c6782b613dc6178b268eb6af14`

Khách hàng chỉ được phép tra cứu và thao tác trên các đơn hàng do chính mình sở hữu. Mọi yêu cầu truy cập đơn hàng của khách hàng khác đều bị máy chủ từ chối ngay lập tức và không tiết lộ bất kỳ thông tin nào về sự tồn tại của đơn hàng đó.

## Xác nhận thao tác có tác động tiền hoặc trạng thái (`ACC-02`)
Quy tắc tham chiếu: `POL-01` | Băm SHA-256: `f3cc4b65c5ca947688fc13d8e30654a87a0b1e3b2d6b9f6a56d638e5cc3f7dfe`

Các thao tác nhạy cảm gồm hủy đơn hoặc đề nghị hoàn tiền bắt buộc phải có bước xác nhận rõ ràng từ khách hàng qua giao diện bảo mật của máy chủ. Mô hình ngôn ngữ không được tự ý phát sinh lệnh xác nhận thay cho người dùng.
