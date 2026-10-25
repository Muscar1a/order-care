# Nghiên cứu dữ liệu cho Order Care

Ngày tra cứu: 25/10/2026. Phạm vi: nguồn dữ liệu cho yêu cầu trong
[bản mô tả dự án](brief.md) và [tài liệu yêu cầu sản phẩm](prd.md).

## 1. Kết luận lựa chọn

Sử dụng Olist cho dữ liệu đơn hàng. Tự tạo chính sách, tài khoản trình diễn, hội
thoại theo tình huống và hồ sơ duyệt để hoàn thành luồng nghiệp vụ. Bitext là
nguồn phụ cho cách diễn đạt yêu cầu bằng tiếng Anh.

Đây là đề xuất cho bản trình diễn nghiên cứu phi thương mại. Không coi dữ liệu
giao dịch là dữ liệu hội thoại hoặc bằng chứng về chính sách hoàn tiền. Không
cần huấn luyện lại mô hình để hoàn thành bản đầu.

| Nguồn | Dữ liệu đã xác nhận từ nhà cung cấp | Vai trò đề xuất | Quyết định |
| --- | --- | --- | --- |
| Olist | Khoảng 100.000 đơn, giai đoạn 2016–2018; nhiều bảng CSV | Đơn hàng, sản phẩm, thanh toán, mốc giao hàng | Nguồn chính |
| Bitext Customer Support | 26.872 cặp hỏi đáp theo mô tả; 27 ý định; tiếng Anh; dữ liệu tổng hợp kết hợp | Câu diễn đạt cho phát triển nhận diện yêu cầu | Nguồn phụ, không chặn bản đầu |
| ABCD | Hơn 10.000 hội thoại giữa người với người; 55 ý định; hành động theo quy trình | Tham khảo hội thoại nhiều lượt | Dự phòng |
| τ-bench, miền bán lẻ | Môi trường mô phỏng gồm chính sách, công cụ, nhiệm vụ và cơ sở dữ liệu | Tham khảo cách đánh giá bằng trạng thái cuối | Dự phòng |
| UCI Online Retail | 541.909 dòng giao dịch, 2010–2011; có dấu hiệu hủy hóa đơn | Phương án giao dịch khác | Không chọn cho bản đầu |

Nguồn cho số liệu:
[Olist](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce),
[Bitext](https://huggingface.co/datasets/bitext/Bitext-customer-support-llm-chatbot-training-dataset), [ABCD](https://github.com/asappresearch/abcd),
[τ-bench](https://github.com/sierra-research/tau2-bench),
[UCI](https://archive.ics.uci.edu/dataset/352/online+retail).

## 2. Mức độ kiểm chứng

Phần này ghi tình trạng tại lượt tra cứu nguồn. Khảo sát tệp Olist sau đó
được ghi riêng trong [báo cáo M0-04](data-profile.md), gồm khóa, quan hệ,
trường thiếu và phân bố trạng thái. [Báo cáo M0-05](data-money.md) bổ sung
đối chiếu tiền theo từng đơn. [Báo cáo M0-06](data-time.md) bổ sung trường
thời gian thiếu, thứ tự mốc và giao trễ theo ngày hẹn; giả định múi giờ
được ghi riêng, chưa được nguồn xác nhận.

- **Đã xác nhận từ nguồn:** mô tả, giấy phép công bố, danh sách tệp và cấu trúc
  mà trang nguồn hiển thị.
- **Đã quan sát mẫu:** trình xem Bitext hiển thị năm cột, ví dụ câu hỏi, nhãn ý
  định và câu trả lời.
- **Chưa kiểm chứng trên tệp:** số dòng thực, phân bố trạng thái, tỷ lệ thiếu,
  khóa ngoại, tổng tiền và chất lượng tiếng Việt.
- **Đề xuất của dự án:** quy tắc nghiệp vụ, mô hình dữ liệu bổ sung, số tình
  huống kiểm thử và ngưỡng nghiệm thu trong tài liệu yêu cầu sản phẩm.

Phiên tra cứu này không tải toàn bộ bộ dữ liệu. Trang Kaggle dùng nội dung động;
phần mô tả Olist đọc được qua chỉ mục tìm kiếm của chính trang nguồn. Không dùng
bản sao từ kho cá nhân để thay nguồn gốc.

## 3. Olist: nguồn giao dịch chính

### 3.1. Độ phù hợp

Olist công bố dữ liệu giao dịch đã ẩn danh. Một đơn có thể chứa nhiều mặt hàng
từ nhiều người bán. Dữ liệu có thông tin thanh toán, vận chuyển và đánh giá.
Nguồn cho phép khảo sát đơn ở nhiều trạng thái.
[Nguồn Olist](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce).

Suy luận cho sản phẩm: dữ liệu này phù hợp cho tra cứu đơn, đối chiếu ngày dự
kiến với ngày giao và tạo tình huống hỗ trợ. Nó không chứng minh một khách hàng
đủ điều kiện hoàn tiền theo chính sách của cửa hàng giả lập.

### 3.2. Tệp cần thu thập

Danh sách dưới đây xuất hiện trên trang Olist. Cột sử dụng là lựa chọn của dự
án. Chương trình nhập phải kiểm tra cột thực trước khi ánh xạ.

| Tệp | Mục đích trong dự án | Mức cần thiết |
| --- | --- | --- |
| `olist_orders_dataset.csv` | Mã đơn, trạng thái, mốc thời gian | Bắt buộc |
| `olist_customers_dataset.csv` | Nối đơn với khách hàng ẩn danh | Bắt buộc |
| `olist_order_items_dataset.csv` | Mặt hàng, người bán, giá và phí vận chuyển | Bắt buộc |
| `olist_order_payments_dataset.csv` | Thành phần thanh toán | Bắt buộc |
| `olist_products_dataset.csv` | Thuộc tính sản phẩm và loại sản phẩm | Bắt buộc |
| `product_category_name_translation.csv` | Tên loại sản phẩm bằng tiếng Anh | Bắt buộc |
| `olist_sellers_dataset.csv` | Người bán của mặt hàng | Tùy chọn |
| `olist_order_reviews_dataset.csv` | Ví dụ phản hồi sau mua | Tùy chọn; không làm nhãn hoàn tiền |
| `olist_geolocation_dataset.csv` | Vị trí địa lý | Bỏ khỏi bản đầu |

Nguồn danh sách tệp:
[Trình xem dữ liệu Olist](https://www.kaggle.com/olistbr/brazilian-ecommerce/home/).

### 3.3. Giới hạn phải giữ trong thiết kế

1. `customer_id` gắn với từng đơn; `customer_unique_id` nhận diện khách mua lại.
   Không dùng hai trường như cùng một khái niệm.
   [Mô tả khách hàng của Olist](https://www.kaggle.com/olistbr/brazilian-ecommerce/home/).
2. ID ẩn danh không phải thông tin xác thực. Dự án phải tạo ánh xạ từ tài khoản
   trình diễn sang khách hàng ở phía máy chủ.
3. Danh mục nguồn không cung cấp hệ thống tài khoản, hồ sơ hỗ trợ, sổ hoàn tiền
   hoặc quyết định duyệt cho ứng dụng này. Dự án phải bổ sung chúng.
4. Mốc giao hàng không cung cấp lịch sử quét vận đơn đầy đủ. Không tạo vị trí
   kiện hàng hoặc số vận đơn dưới nhãn dữ liệu thật.
5. Trạng thái cuối trong CSV không đủ để tái tạo mọi trạng thái quá khứ. Tình
   huống cần lịch sử bổ sung phải mang nhãn giả lập.
6. Nhận xét của khách không xác nhận kiện hàng thất lạc, hàng lỗi hoặc khoản
   tiền được hoàn. Dùng chúng như văn bản không đáng tin cậy.
7. Dữ liệu 2016–2018 cần ngày mô phỏng cố định. Không so hạn giao với ngày trên
   máy để kết luận mọi đơn lịch sử đều trễ.

Các mục 2–7 là kết luận thiết kế từ phạm vi dữ liệu công bố; chúng chưa thay thế
báo cáo khảo sát tệp.

### 3.4. Giấy phép và cách lấy

Trang Olist ghi **CC BY-NC-SA 4.0**.
[Giấy phép trên trang nguồn](https://www.kaggle.com/olistbr/brazilian-ecommerce/home/). Giấy phép yêu cầu ghi công, nêu thay đổi, giới hạn mục đích thương mại và áp
dụng điều kiện chia sẻ tương ứng cho bản phái sinh được phân phối.
[Điều khoản Creative Commons](https://creativecommons.org/licenses/by-nc-sa/4.0/).

1. Mở trang nguồn Olist.
2. Dùng chức năng tải xuống; đăng nhập nếu Kaggle yêu cầu.
3. Lưu phiên bản nguồn, ngày tải và bản giấy phép cùng bản dữ liệu.
4. Giữ tệp gốc ở thư mục dữ liệu cục bộ ngoài phần mã được công bố.
5. Chỉ phân phối trích xuất sau khi kiểm tra điều kiện của giấy phép.

Quyết định sản phẩm: dùng Olist cho nghiên cứu phi thương mại. Một bản thương
mại cần nguồn giao dịch có quyền sử dụng phù hợp; không mặc định quyền dùng
thương mại từ việc dữ liệu được tải công khai.

## 4. Bitext: nguồn câu diễn đạt bổ sung

Bitext công bố dữ liệu tiếng Anh theo phương pháp tổng hợp kết hợp, với các
trường `flags`, `instruction`, `category`, `intent`, `response`. Mô tả nêu
26.872 cặp hỏi đáp và 27 ý định. Giấy phép công bố là **CDLA-Sharing-1.0**.
[Bản mô tả bộ dữ liệu và mẫu](https://huggingface.co/datasets/bitext/Bitext-customer-support-llm-chatbot-training-dataset).

Trình xem hiển thị 11 giá trị `category`; phần mô tả ghi 10 nhóm. Đây là mâu
thuẫn quan sát được. Chương trình nhập phải đếm nhãn từ bản CSV đã chốt; không
lấy số nhóm từ phần mô tả để ghi cố định trong mã.
[Trình xem bộ dữ liệu](https://huggingface.co/datasets/bitext/Bitext-customer-support-llm-chatbot-training-dataset).

Tệp được công bố là
`Bitext_Sample_Customer_Support_Training_Dataset_27K_responses-v11.csv`.
[Danh sách tệp](https://huggingface.co/datasets/bitext/Bitext-customer-support-llm-chatbot-training-dataset/tree/main).

Đề xuất sử dụng:

- Lọc yêu cầu tra cứu đơn, hủy đơn, hỏi hoàn tiền và gặp nhân viên.
- Giữ câu hỏi cùng nhãn gốc để kiểm tra cách phân loại yêu cầu.
- Xác nhận các nhãn thực tế sau khi tải, gồm nhãn có trong dữ liệu nhưng thiếu
  trong danh sách tóm tắt của bản mô tả bộ dữ liệu.
- Tự viết đáp án theo chính sách Order Care. Không dùng `response` gốc làm hướng
  dẫn nghiệp vụ hoặc kết quả đúng cho công cụ.
- Nếu dịch câu hỏi, lưu liên kết đến mẫu gốc và nhãn bản dịch.
- Đặt mọi bản dịch và câu gần trùng trong cùng một phần dữ liệu.
- Không dùng nguồn này để khẳng định chất lượng hội thoại tiếng Việt.

CDLA-Sharing-1.0 có điều kiện riêng khi công bố dữ liệu và dữ liệu đã sửa. Lưu
thông báo nguồn, giấy phép và thay đổi cùng bản phân phối.
[Văn bản CDLA](https://cdla.dev/sharing-1-0/).

## 5. Các nguồn dự phòng

### 5.1. ABCD

ABCD do ASAPP Research công bố. Bộ dữ liệu tập trung vào hội thoại có chuỗi hành
động theo hướng dẫn, gồm hơn 10.000 hội thoại và 55 ý định. Kho cung cấp
`data/abcd_v1.1.json.gz`.
[Nguồn và cách lấy](https://github.com/asappresearch/abcd). Kho công bố giấy
phép MIT.
[Giấy phép ABCD](https://github.com/asappresearch/abcd/blob/master/LICENSE).

Không chọn làm nguồn bắt buộc vì quy trình, thực thể và chính sách của ABCD cần
ánh xạ sang cửa hàng trong tài liệu yêu cầu sản phẩm. Nếu dùng sau này, giữ
nguyên phân chia dữ liệu gốc khi có thể; không coi đây là hội thoại Olist.

### 5.2. τ-bench, miền bán lẻ

Kho hiện dùng đường dẫn `sierra-research/tau2-bench`. Tài liệu mô tả môi trường
gồm chính sách, công cụ và nhiệm vụ. Miền bán lẻ có các tệp như `db.json`,
`policy.md`, `tasks.json`.
[Tài liệu](https://github.com/sierra-research/tau2-bench),
[thư mục bán lẻ](https://github.com/sierra-research/tau2-bench/tree/main/data/tau2/domains/retail). Kho công bố MIT.
[Giấy phép](https://github.com/sierra-research/tau2-bench/blob/main/LICENSE).

Kho `sierra-research/tau-bench` cũ cảnh báo nhiệm vụ đã lỗi thời và dẫn sang kho
tiếp nối. [Thông báo của tác giả](https://github.com/sierra-research/tau-bench). Nếu dùng, chốt bản phát hành hoặc mã lần ghi nhận thay đổi. Không dựa vào tên
kho để suy ra phiên bản bộ đánh giá chuẩn. Không so điểm Order Care với bảng xếp
hạng khi chính sách và môi trường khác nhau.

### 5.3. UCI Online Retail

UCI công bố 541.909 dòng giao dịch của cửa hàng tại Anh trong 2010–2011.
`InvoiceNo` bắt đầu bằng `c` biểu thị hóa đơn hủy. Nguồn ghi CC BY 4.0.
[Bộ dữ liệu và chức năng tải](https://archive.ics.uci.edu/dataset/352/online+retail).

Không chọn thay Olist vì bộ này không cung cấp mốc giao hàng cần cho luồng giao
trễ. Hóa đơn hủy cũng không thay thế sổ hoàn tiền và hồ sơ duyệt. Không nối ID
giữa hai bộ dữ liệu độc lập.

## 6. Dữ liệu dự án cần tự tạo

Các số lượng trong bảng là mức tối thiểu đề xuất. Tài sản M0 hiện có và bằng
chứng kiểm tra nằm trong [danh sách kiểm tra](checklist.md). Bộ ca là đặc tả
đánh giá; chưa có kết quả nghiệm thu ứng dụng.

| Tài sản | Mức tối thiểu | Quy tắc tạo |
| --- | --- | --- |
| Chính sách cửa hàng | 8 tài liệu | Theo danh mục trong tài liệu yêu cầu sản phẩm; cùng một nguồn quy tắc |
| Tình huống trình diễn | 40 | Có ngày mô phỏng, nguồn dữ liệu và kết quả mong đợi |
| Tài khoản trình diễn | 3 khách hàng, 1 nhân viên, 1 người duyệt | ID giả; quyền do máy chủ cấp |
| Hội thoại phát triển | 100 | Tiếng Việt và tiếng Anh; không trùng nhóm tình huống với bộ nghiệm thu |
| Ca nghiệm thu khóa trước | 200 | Theo phân bổ và tiêu chí trong tài liệu yêu cầu sản phẩm |
| Hồ sơ duyệt mẫu | 12 | Chờ duyệt, từ chối, hết hạn, xung đột và hoàn tất mô phỏng |

Tình huống tổng hợp phải có `source_type=synthetic`, mã tình huống, phiên bản
bộ tạo và giá trị khởi tạo bộ sinh dữ liệu. Nếu biến đổi dòng Olist, lưu ID gốc
cùng danh sách trường đã đổi. Không tuyên bố các bản biến đổi là độc lập với
giấy phép của dữ liệu nguồn.

## 7. Kế hoạch nhập và kiểm tra dữ liệu

1. Tạo bản kê nguồn: URL, nhà cung cấp, giấy phép, phiên bản hoặc mã lần ghi
   nhận thay đổi, ngày tải, tên tệp, kích thước và SHA-256.
2. Kiểm tra tiêu đề, kiểu dữ liệu, số dòng và khóa của từng tệp.
3. Xuất phân bố trạng thái và tỷ lệ thiếu theo từng cột nghiệp vụ.
4. Kiểm tra khóa nối trước khi tổng hợp theo đơn. Tổng hợp thanh toán và mặt
   hàng riêng để tránh nhân bản số tiền qua phép nối nhiều–nhiều.
5. Giữ nguyên ID, số 0 đầu mã vùng và giá trị tiền chính xác.
6. Lưu thời gian gốc. Ghi rõ giả định múi giờ khi chuyển đổi.
7. Đưa dòng lỗi vào danh sách cách ly có lý do. Không sửa hoặc bỏ âm thầm.
8. Xuất báo cáo số dòng vào, số dòng hợp lệ và số dòng cách ly.
9. Sinh tài khoản và tình huống giả lập sau khi dữ liệu gốc qua kiểm tra.
10. Khóa phiên bản dữ liệu, chính sách và bộ nghiệm thu trước đánh giá.

Đầu ra khảo sát bắt buộc: số đơn sử dụng được, số đơn thiếu thanh toán, sai lệch
tiền, trạng thái không hỗ trợ, mốc thời gian bất thường và mức phủ từng tình
huống. [Báo cáo M0-04](data-profile.md) xác định số đơn thiếu bản ghi thanh
toán và các vấn đề về khóa, quan hệ, trường thiếu. [Báo cáo M0-05](data-money.md)
xác định sai lệch tiền. [Báo cáo M0-06](data-time.md) xác định trường thời
gian thiếu, các mốc cần xem xét và giao trễ theo ngày hẹn.
[Báo cáo M0-07](data-flows.md) ghi số ứng viên theo luồng trên dữ liệu nguồn.
[Báo cáo nhập](../data/reports/ingest-summary.json) ghi tập hợp lệ và dòng cách
ly, gồm dòng hàng tham chiếu sản phẩm bị loại. Các số này có phạm vi khác nhau.

## 8. Điều kiện để bắt đầu triển khai

- Có bản Olist cùng bản kê nguồn và giấy phép.
- Có báo cáo khảo sát, không chỉ số liệu từ trang giới thiệu.
- Có quy tắc giả lập được đánh dấu rõ trong giao diện và dữ liệu.
- Có chính sách máy đọc được khớp với chính sách để truy xuất.
- Có nhóm ca phát triển và nhóm ca nghiệm thu tách biệt.
- Có phương án chạy bằng dữ liệu kiểm thử cố định nếu máy không có quyền tải
  Kaggle.

Dữ liệu kiểm thử cố định đủ để phát triển và kiểm tra luồng. Mốc nghiệm thu tích
hợp Olist vẫn cần dữ liệu Olist thật qua kiểm tra như tài liệu yêu cầu sản phẩm
quy định.
