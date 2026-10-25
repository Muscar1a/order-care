# Xác định dữ liệu dùng được cho từng luồng — M0-07

Báo cáo do `scripts/classify_olist_flows.py` tạo từ 99.441 đơn Olist.
Phù hợp với PRD §4, §6.1, §6.3, §6.4, §8.1 và tài liệu nghiên cứu dữ liệu §7–8.

## 1. Ánh xạ trạng thái nguồn Olist sang trạng thái chuẩn hóa

Olist có 8 trạng thái đơn hàng. Bảng dưới đây công bố quy tắc ánh xạ và kết quả xử lý nghiệp vụ:

| Trạng thái nguồn | Số đơn | Trạng thái chuẩn hóa | Giai đoạn vòng đời | Phân loại mặc định | Cơ sở xử lý |
| --- | ---: | --- | --- | --- | --- |
| `delivered` | 96478 | `delivered` | `completed` | `delivered_completed` | Mặc định hoàn tất giao hàng (POL-02); nếu khách báo chưa nhận/lỗi thì chuyển xác minh (POL-08) |
| `shipped` | 1107 | `shipped` | `in_transit` | `cannot_cancel` | Đã bàn giao vận chuyển; không thuộc hủy tự phục vụ (POL-06); có thể xét giao trễ |
| `canceled` | 625 | `canceled` | `canceled` | `refund_eligible_if_paid` | Đã hủy và có thanh toán hợp lệ thì đủ điều kiện hoàn tiền (POL-07) |
| `unavailable` | 609 | `unavailable` | `unfulfillable` | `needs_review` | Dữ liệu thiếu dòng hàng hoặc không rõ trạng thái giao dịch (POL-09) |
| `invoiced` | 314 | `invoiced` | `pre_fulfillment` | `cannot_self_cancel` | Không thuộc các trạng thái được gửi đề nghị hủy theo POL-05; chuyển nhân viên nếu cần can thiệp |
| `processing` | 301 | `processing` | `pre_fulfillment` | `cancel_eligible` | Chưa bàn giao vận chuyển, tiền đối chiếu khớp (POL-05) |
| `created` | 5 | `created` | `pre_fulfillment` | `needs_review` | Cả 5 đơn created trong Olist đều thiếu dòng hàng nên cần nhân viên xem xét |
| `approved` | 2 | `approved` | `pre_fulfillment` | `cancel_eligible` | Chưa bàn giao đơn vị vận chuyển, tiền đối chiếu khớp (POL-05) |

## 2. Số lượng đơn dùng được cho từng luồng nghiệp vụ

Bảng phân loại 99.441 đơn nguồn theo trạng thái và số học tiền.
Đây là số ứng viên, chưa xác nhận đủ điều kiện hành động. Các kiểm tra
thời gian, phương thức thanh toán và dòng cách ly vẫn áp dụng trước khi dùng đơn.
Bản nhập hợp lệ có thể thiếu dòng hàng đã cách ly; không dùng tổng nguồn thay cho tổng bản nhập.

| Luồng nghiệp vụ | Số đơn Olist thực tế | Tỷ lệ | Ghi chú điều kiện |
| --- | ---: | ---: | --- |
| Tra cứu đơn (Toàn bộ) | 99441 | 100% | Tất cả đơn Olist đều có thể tra cứu theo quyền chủ đơn (FR-04) |
| Tra cứu đơn (Tiền khớp, không phải unavailable) | 98083 | 98.63% | Chưa kết luận mốc thời gian hoặc toàn bộ dữ liệu hợp lệ |
| Ứng viên gửi đề nghị hủy (POL-05) | 303 | 0.30% | Đơn ở `approved` hoặc `processing`, chưa bàn giao vận chuyển, tiền khớp; vẫn cần xác nhận và người duyệt |
| Không thuộc hủy tự phục vụ (POL-06) | 97585 | 98.13% | Đơn `shipped` (1107) hoặc `delivered` (96478); cần chuyển nhân viên nếu muốn can thiệp |
| Ứng viên đề nghị hoàn sau hủy (POL-07) | 459 | 0.46% | Đơn đã hủy (`canceled`), tiền nguồn khớp; cần kiểm tra chất lượng và sổ tiền trước đề nghị |
| Đơn đang vận chuyển (Ứng viên giao trễ) | 1107 | 1.11% | Đơn đã gửi (`shipped`), chưa có ngày giao khách hàng |
| Đơn đã giao chuẩn (POL-02) | 95908 | 96.45% | Đơn đã giao (`delivered`) có tiền đối chiếu khớp |
| Tổng đơn cần nhân viên xem xét (`needs_review` / POL-09) | 1358 | 1.37% | Lệch tiền, thiếu dòng hàng, thiếu thanh toán hoặc trạng thái `unavailable` |

### 2.1. Phân rã các trường hợp cần nhân viên xem xét (`needs_review`)

| Nguyên nhân cần xem xét | Số đơn Olist | Điều khoản áp dụng | Xử lý nghiệp vụ |
| --- | ---: | --- | --- |
| Lệch tiền (mismatched) | 576 | POL-09, PRD §6.3 | Chuyển nhân viên; chặn tạo đề nghị hoàn tự động |
| Thiếu dòng hàng (missing items) | 775 | POL-09, PRD §6.3 | Chuyển nhân viên xác minh giỏ hàng |
| Thiếu bản ghi thanh toán | 1 | POL-09, PRD §6.3 | Chuyển nhân viên kiểm tra cổng thanh toán |
| Trạng thái bất thường (`unavailable`) | 609 | POL-09, PRD §8.1 | Chuyển nhân viên; hàng không khả dụng |

## 3. Các tình huống bắt buộc dùng dữ liệu giả lập

Do Olist là dữ liệu lịch sử đóng (kết thúc năm 2018), các tình huống nghiệp vụ động dưới đây bắt buộc phải tạo qua dữ liệu giả lập có nhãn (`source_type=synthetic`):

1. **SLA Giao trễ theo thời gian thực (POL-03, POL-04):** Đơn đang giao (`shipped`) với `business_time` được đặt tại các điểm ranh giới: đúng ngày hẹn, ngày hẹn + 1 ngày, ngày hẹn + 6 ngày, và ngày hẹn + 7 ngày (đủ điều kiện hoàn tiền).
2. **Tranh chấp giao hàng (POL-08):** Đơn ghi nhận `delivered` nhưng khách báo chưa nhận được hàng, cần tạo ca hỗ trợ xác minh với hãng vận chuyển.
3. **Hàng lỗi, bể vỡ hoặc thiếu phụ kiện (POL-08):** Khách báo hàng lỗi sau khi nhận hàng, hệ thống ghi nhận bằng chứng và chuyển nhân viên.
4. **Cạnh tranh yêu cầu và xung đột (POL-10):** Hai yêu cầu hủy/hoàn gửi đồng thời từ hai thẻ trình duyệt hoặc trùng khóa yêu cầu.
5. **Hết hạn xác nhận (15 phút) và hết hạn duyệt (24 giờ):** Kiểm tra thời hạn theo đồng hồ máy chủ UTC.
6. **Từ chối đề nghị duyệt:** Người duyệt từ chối đề nghị hoàn tiền kèm lý do bắt buộc.
7. **Lỗi thực thi và khôi phục:** Giả lập sự cố trong giao dịch hoàn tiền mô phỏng để chứng minh tính nguyên tố (ACID).

Toàn bộ tình huống giả lập được ghi rõ nguồn gốc, mã đơn gốc (nếu biến đổi), phiên bản bộ sinh và giá trị khởi tạo ngẫu nhiên.