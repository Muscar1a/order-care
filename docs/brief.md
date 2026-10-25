# Trợ lý hỗ trợ và giải quyết vấn đề đơn hàng

**Trợ lý hỗ trợ và giải quyết vấn đề đơn hàng** là hệ thống hỗ trợ khách hàng
bằng trí tuệ nhân tạo. Hệ thống tự động tra cứu đơn hàng, xử lý vấn đề giao
hàng, tiếp nhận yêu cầu hủy và thực hiện quy trình hoàn tiền cho các nền tảng
thương mại điện tử.

Dự án kết hợp **trí tuệ nhân tạo hội thoại, truy xuất thông tin để tạo câu trả
lời có nguồn (RAG), tác tử chọn hành động theo kết quả công cụ (ReAct) và cơ chế
con người tham gia quyết định (HITL)**. Hệ thống hỗ trợ theo ngữ cảnh nhưng vẫn
để con người kiểm soát các thao tác nghiệp vụ nhạy cảm.

## Chức năng chính

- **Hỗ trợ qua hội thoại:** Hiểu yêu cầu của khách hàng và duy trì ngữ cảnh qua
  nhiều lượt trao đổi.
- **Truy xuất kiến thức (RAG):** Tìm thông tin liên quan trong chính sách đổi
  trả, hoàn tiền, hủy đơn và vận chuyển để tạo câu trả lời có căn cứ.
- **Tác tử ReAct và lời gọi công cụ:** Truy vấn cơ sở dữ liệu đơn hàng, kiểm tra
  trạng thái giao hàng, xác định điều kiện hoàn tiền và thực hiện hành động được
  phép qua giao diện lập trình ứng dụng (API) có cấu trúc.
- **Kiểm soát quyền và HITL:** Kiểm tra quyền sử dụng công cụ, chặn thao tác
  trái phép và yêu cầu con người phê duyệt thao tác nhạy cảm như hoàn tiền.
- **Theo dõi và đánh giá:** Ghi nhận quyết định của tác tử, kết quả công cụ,
  chất lượng câu trả lời, độ trễ và tỷ lệ hoàn thành quy trình.

## Nguồn dữ liệu

Dự án dùng **bộ dữ liệu thương mại điện tử Brazil của Olist**, gồm khoảng
100.000 đơn hàng thực cùng dữ liệu thanh toán, giao hàng, khách hàng và đánh giá
liên quan.

Dữ liệu tổng hợp bổ sung cung cấp hội thoại khách hàng, chính sách nghiệp vụ,
yêu cầu hoàn tiền và quy trình phê duyệt khi không có dữ liệu vận hành thực.

## Quy trình dự kiến

**Yêu cầu của khách → Hiểu ý định → Truy xuất thông tin hoặc gọi công cụ → Kiểm
tra chính sách → Con người phê duyệt nếu cần → Giải quyết yêu cầu**

Ví dụ, khi khách yêu cầu hoàn tiền do giao trễ, tác tử tra cứu chi tiết đơn
hàng, tìm chính sách hoàn tiền phù hợp, kiểm tra điều kiện và tạo đề nghị để con
người phê duyệt thay vì tự động thực hiện giao dịch hoàn tiền.

## Sản phẩm bàn giao dự kiến

Ứng dụng trí tuệ nhân tạo có thể tái lập và được đóng gói trong môi trường chạy
cô lập, gồm giao diện hội thoại, kho kiến thức chính sách, API quản lý đơn hàng,
cơ chế điều phối tác tử, trang phê duyệt và quy trình đánh giá tự động.

**Mục tiêu chính:** Chứng minh tác tử dùng mô hình ngôn ngữ có thể kết hợp an
toàn truy xuất kiến thức, truy cập dữ liệu có cấu trúc và hành động nghiệp vụ có
kiểm soát để giải quyết yêu cầu hỗ trợ khách hàng thực tế.
