# Quản lý Đơn hàng & Điều khoản Sử dụng (Orders & Terms)

## Hủy đơn hàng tự phục vụ trước khi bàn giao vận chuyển (`AMZ-ORD-CANCEL-PRE`)
**Mã quy tắc đối soát:** `POL-AMZ-ORD-01`  
**Hiệu lực:** 2016-01-01 đến 2030-12-31

Khách hàng được quyền tự hủy đơn hàng trực tuyến trên hệ thống miễn là đơn hàng chưa chuyển sang giai đoạn chuẩn bị xuất kho giao cho đối tác vận chuyển. Khoản thanh toán trước sẽ được tự động giải tỏa hoàn trả 100%.

## Khóa tính năng tự hủy khi đơn hàng đã bàn giao vận chuyển (`AMZ-ORD-CANCEL-POST`)
**Mã quy tắc đối soát:** `POL-AMZ-ORD-02`  
**Hiệu lực:** 2016-01-01 đến 2030-12-31

Khi kiện hàng đã được đóng gói và bàn giao cho tài xế hoặc trung tâm khai thác bưu cục, tính năng hủy đơn bị khóa. Khách hàng cần nhận hàng và làm thủ tục gửi trả theo quy trình đổi trả hàng chuẩn.

## Vòng đời trạng thái đơn hàng chuẩn hóa (`AMZ-ORD-STATUS-FLOW`)
**Mã quy tắc đối soát:** `POL-AMZ-ORD-03`  
**Hiệu lực:** 2016-01-01 đến 2030-12-31

Trạng thái đơn hàng tiến triển tuần tự qua các mốc: Vừa đặt (Ordered), Đã xác nhận thanh toán (Approved), Đang chuẩn bị hàng (Preparing for Dispatch), Đang vận chuyển (Dispatched) và Đã giao (Delivered).

## Thời điểm chuyển giao rủi ro mất mát hàng hóa (`AMZ-ORD-RISK-LOSS`)
**Mã quy tắc đối soát:** `POL-AMZ-ORD-04`  
**Hiệu lực:** 2016-01-01 đến 2030-12-31

Đối với các sản phẩm do sàn vận chuyển, rủi ro mất mát và quyền sở hữu hàng hóa chỉ chính thức chuyển giao cho khách hàng tại thời điểm đơn vị vận chuyển giao thành công kiện hàng tại địa chỉ đăng ký.

## Chính sách đối soát và xử lý sai sót giá niêm yết (`AMZ-ORD-PRICE-ERROR`)
**Mã quy tắc đối soát:** `POL-AMZ-ORD-05`  
**Hiệu lực:** 2016-01-01 đến 2030-12-31

Trong trường hợp xảy ra lỗi hiển thị giá rõ ràng do sự cố kỹ thuật, hệ thống có quyền hủy đơn hàng trước khi giao và hoàn lại đầy đủ tiền, đồng thời thông báo giải thích chi tiết cho khách hàng.

## Bảo hành chính hãng sau thời hạn đổi trả 30 ngày (`AMZ-ORD-WARRANTY`)
**Mã quy tắc đối soát:** `POL-AMZ-ORD-06`  
**Hiệu lực:** 2016-01-01 đến 2030-12-31

Sau khi hết hạn mức đổi trả 30 ngày của sàn, sản phẩm gặp sự cố kỹ thuật sẽ được hưởng chế độ bảo hành sửa chữa trực tiếp từ trung tâm bảo hành ủy quyền của nhà sản xuất theo phiếu bảo hành đi kèm.

## Thời hạn 24 giờ cập nhật phương thức khi thẻ thanh toán bị từ chối (`AMZ-ORD-PAYMENT-DECLINE`)
**Mã quy tắc đối soát:** `POL-AMZ-ORD-07`  
**Hiệu lực:** 2016-01-01 đến 2030-12-31

Nếu thẻ thanh toán của khách bị ngân hàng từ chối ủy quyền khi đơn chuẩn bị xuất kho, đơn hàng sẽ được giữ chỗ trong 24 giờ để khách hàng cập nhật số thẻ mới trước khi hệ thống tự động hủy đơn.

## Giới hạn số lượng mua tối đa chống đầu cơ hàng hóa (`AMZ-ORD-QUANTITY-LIMIT`)
**Mã quy tắc đối soát:** `POL-AMZ-ORD-08`  
**Hiệu lực:** 2016-01-01 đến 2030-12-31

Nhằm bảo đảm quyền lợi cho người tiêu dùng cá nhân, sàn áp dụng giới hạn số lượng tối đa cho mỗi hộ gia đình hoặc địa chỉ đối với các mặt hàng giảm giá sâu, sữa bột hoặc linh kiện máy tính.

## Xử lý giao dịch trái phép và bảo vệ an toàn tài khoản (`AMZ-ORD-UNAUTHORIZED`)
**Mã quy tắc đối soát:** `POL-AMZ-ORD-09`  
**Hiệu lực:** 2016-01-01 đến 2030-12-31

Khách hàng phát hiện các khoản trừ tiền mua sắm không rõ nguồn gốc trên tài khoản cần thông báo ngay lập tức. Sàn sẽ đóng băng đơn hàng đang xử lý và hỗ trợ hoàn lại 100% tiền bị kẻ gian lợi dụng.

## Kênh liên lạc chính thức và phòng chống lừa đảo giả mạo (`AMZ-ORD-COMMUNICATION`)
**Mã quy tắc đối soát:** `POL-AMZ-ORD-10`  
**Hiệu lực:** 2016-01-01 đến 2030-12-31

Hệ thống chỉ gửi thông báo xác nhận đơn hàng qua địa chỉ email chính thức và trung tâm tin nhắn trên ứng dụng. Sàn không bao giờ gọi điện yêu cầu khách hàng cung cấp mật khẩu hoặc mã OTP ngân hàng.
