# Xử lý Sự cố Kiện hàng (Package Exceptions)

## Xử lý kiện hàng báo giao thành công nhưng chưa nhận (`AMZ-EXC-MISSING-DEL`)
**Mã quy tắc đối soát:** `POL-AMZ-EXC-01`  
**Hiệu lực:** 2026-01-01 đến 2030-12-31

Khi mã vận đơn cập nhật trạng thái đã giao nhưng khách hàng chưa nhận được, người nhận cần kiểm tra khu vực nhận hàng an toàn, hỏi người thân hoặc hàng xóm và chờ thêm 36 giờ đề phòng nhân viên giao hàng quét mã sớm trước khi phát.

## Xử lý kiện hàng bị thiếu sản phẩm bên trong (`AMZ-EXC-MISSING-ITEM`)
**Mã quy tắc đối soát:** `POL-AMZ-EXC-02`  
**Hiệu lực:** 2026-01-01 đến 2030-12-31

Trường hợp mở hộp hàng và phát hiện thiếu một hoặc nhiều sản phẩm so với phiếu đóng gói, khách hàng cần thông báo sự cố trong vòng 7 ngày làm việc để được hỗ trợ giao bù sản phẩm thiếu hoặc hoàn tiền tương ứng.

## Kiện hàng không thể phát do sai địa chỉ hoặc vắng nhà (`AMZ-EXC-UNDELIV`)
**Mã quy tắc đối soát:** `POL-AMZ-EXC-03`  
**Hiệu lực:** 2026-01-01 đến 2030-12-31

Khi hãng vận chuyển thử phát hàng nhiều lần không thành công hoặc nhãn địa chỉ không đầy đủ, kiện hàng sẽ tự động chuyển hoàn về kho của sàn. Bưu kiện không thể phát chuyển sang trạng thái kết thúc hành trình.

## Tự động hoàn tiền toàn bộ cho đơn không thể phát (`AMZ-EXC-UNDELIV-REF`)
**Mã quy tắc đối soát:** `POL-AMZ-EXC-04`  
**Hiệu lực:** 2026-01-01 đến 2030-12-31

Ngay khi kiện hàng không thể phát được hoàn trả nhập kho thành công, hệ thống tự động xử lý hoàn lại 100% tiền hàng và phí vận chuyển cho khách hàng. Đơn hàng không thể phát lại mà khách cần tạo đơn mới nếu vẫn có nhu cầu.

## Bảo hiểm rách vỡ và hư hỏng bao bì trong quá trình vận chuyển (`AMZ-EXC-DAMAGED-BOX`)
**Mã quy tắc đối soát:** `POL-AMZ-EXC-05`  
**Hiệu lực:** 2026-01-01 đến 2030-12-31

Khách hàng có quyền từ chối nhận hàng nếu quan sát thấy thùng hàng bên ngoài bị ướt, thủng hoặc móp méo nghiêm trọng. Nhân viên giao nhận sẽ lập biên bản và hệ thống tự động hủy đơn bồi hoàn.

## Điều tra mất cắp tại ngưỡng cửa sau khi phát hàng (`AMZ-EXC-PORCH-PIRACY`)
**Mã quy tắc đối soát:** `POL-AMZ-EXC-06`  
**Hiệu lực:** 2026-01-01 đến 2030-12-31

Nếu khách hàng nghi ngờ kiện hàng bị đánh cắp trước cửa sau khi giao thành công, bộ phận bảo an sàn sẽ đối soát dữ liệu định vị GPS của xe giao hàng và ảnh chụp hiện trường để tiến hành gửi lại hàng hoặc bồi thường.

## Nhận nhầm kiện hàng của người khác hoặc sai sản phẩm hoàn toàn (`AMZ-EXC-WRONG-ITEM`)
**Mã quy tắc đối soát:** `POL-AMZ-EXC-07`  
**Hiệu lực:** 2026-01-01 đến 2030-12-31

Trường hợp nhận nhầm gói hàng mang tên người nhận khác hoặc hoàn toàn sai chủng loại, khách hàng chỉ cần chụp ảnh nhãn dán gói hàng. Sàn sẽ lập tức giao đơn hàng đúng và điều nhân viên qua thu hồi kiện nhầm miễn phí.

## Xử lý hàng vỡ đổ chất lỏng hoặc hóa chất nguy hại (`AMZ-EXC-LEAKING-HAZARD`)
**Mã quy tắc đối soát:** `POL-AMZ-EXC-08`  
**Hiệu lực:** 2026-01-01 đến 2030-12-31

Đối với các sản phẩm tẩy rửa, chất lỏng gia dụng hoặc thủy tinh bị vỡ nát rò rỉ trong hộp, khách hàng được yêu cầu tiêu hủy an toàn tại chỗ và không được gửi ngược qua đường bưu điện vì lý do an toàn vận tải.

## Kiểm tra tình trạng đơn hàng giao nhiều kiện cách ngày (`AMZ-EXC-PARTIAL-DEL`)
**Mã quy tắc đối soát:** `POL-AMZ-EXC-09`  
**Hiệu lực:** 2026-01-01 đến 2030-12-31

Khi một đơn hàng có nhiều mã vận đơn cho từng thùng hàng riêng biệt, các thùng hàng có thể đến vào các khung giờ khác nhau. Khách hàng theo dõi từng kiện độc lập trên cổng thông tin trước khi báo thiếu hàng.
