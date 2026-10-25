# Tài liệu yêu cầu sản phẩm — Trợ lý hỗ trợ và giải quyết vấn đề đơn hàng

Phiên bản: 1.0. Ngày: 25/10/2026. Trạng thái: đề xuất để triển khai. Nguồn yêu
cầu: [bản mô tả dự án](brief.md). Nguồn dữ liệu và giới hạn kiểm chứng:
[nghiên cứu dữ liệu](data-research.md).

## 1. Quyết định sản phẩm

Order Care là ứng dụng hỗ trợ đơn hàng bằng hội thoại. Khách hàng tra cứu đơn,
hỏi chính sách, báo giao trễ, yêu cầu hủy và đề nghị hoàn tiền. Ứng dụng dùng dữ
liệu có cấu trúc để xác nhận sự kiện. Ứng dụng dùng chính sách có phiên bản để
giải thích quy định. Con người duyệt mọi thao tác hủy đơn hoặc hoàn tiền trong
bản đầu.

Bản đầu là ứng dụng trình diễn nghiên cứu phi thương mại. Nó phải hoàn thành
luồng từ câu hỏi tới kết quả nghiệp vụ mô phỏng. Một giao diện hội thoại chỉ trả
lời văn bản hoặc chỉ tạo hồ sơ chờ duyệt chưa đủ nghiệm thu.

### 1.1. Cơ sở và giả định

| Mã | Nội dung | Mức xác nhận |
| --- | --- | --- |
| F-01 | Bản mô tả dự án yêu cầu hội thoại, RAG, ReAct, công cụ, con người duyệt và đánh giá | Đã đọc bản mô tả dự án |
| F-02 | Olist công bố khoảng 100.000 đơn trong 2016–2018 | Đã đối chiếu trang nguồn |
| F-03 | Olist công bố CC BY-NC-SA 4.0 | Đã đối chiếu trang nguồn |
| F-04 | Thư mục hiện có bản mô tả dự án và hướng dẫn dự án; chưa có ứng dụng để kiểm tra | Đã kiểm tra tệp trong thư mục làm việc |
| A-01 | Người dùng chính dùng tiếng Việt; tiếng Anh là ngôn ngữ phụ | Giả định sản phẩm |
| A-02 | Một cửa hàng giả lập, một đồng tiền BRL, một môi trường trình diễn | Giả định sản phẩm |
| A-03 | Mọi giao dịch tiền và thao tác vận chuyển đều mô phỏng | Giả định sản phẩm |
| A-04 | Các ngưỡng, thời hạn và quy tắc ở mục 8 là chính sách tự tạo | Đề xuất, không phải chính sách Olist |
| A-05 | Số lượng tình huống và chỉ tiêu chất lượng là mục tiêu nghiệm thu | Đề xuất, chưa có số đo thực |

Nguồn F-02 và F-03: [Olist](https://www.kaggle.com/olistbr/brazilian-ecommerce). Giới hạn phi thương mại theo
[CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/).

### 1.2. Thuật ngữ

- **AI:** trí tuệ nhân tạo.
- **API:** giao diện lập trình ứng dụng, dùng để gọi chức năng của máy chủ.
- **ID:** mã định danh của một tài nguyên.
- **BRL:** mã đồng real Brazil; centavo là đơn vị nhỏ nhất, bằng 1/100 real.
- **Mã băm:** giá trị tính từ nội dung để kiểm tra tính toàn vẹn hoặc đối chiếu
  phiên bản.
- **Giá trị khởi tạo bộ sinh dữ liệu:** đầu vào cố định để tái tạo cùng dữ liệu
  giả lập.
- **Môi trường chạy cô lập:** gói ứng dụng và phụ thuộc để chạy nhất quán giữa
  các máy.
- **LLM:** mô hình ngôn ngữ dùng để hiểu yêu cầu và tạo câu trả lời.
- **RAG:** truy xuất đoạn chính sách trước khi tạo câu trả lời.
- **ReAct:** chu trình chọn hành động, gọi công cụ và đọc kết quả để chọn bước
  tiếp theo. Dự án lưu hành động và bằng chứng cần thiết.
- **HITL:** con người tham gia quyết định thao tác nhạy cảm.
- **Công cụ:** hàm có đầu vào, đầu ra và quyền cụ thể do máy chủ thực thi.
- **Dữ liệu kiểm thử cố định:** dữ liệu giả lập cố định để kiểm thử hoặc chạy
  trình diễn.
- **Tình huống:** bộ dữ liệu, thời điểm nghiệp vụ và kết quả mong đợi của một ca
  hỗ trợ.
- **Tính chống trùng:** cùng một yêu cầu được gửi lại chỉ tạo một kết quả.
- **P0:** bắt buộc trước nghiệm thu bản đầu. **P1:** phần bổ sung sau P0.
  **P2:** ngoài bản đầu.

## 2. Vấn đề, mục tiêu và phạm vi

### 2.1. Vấn đề cần giải quyết

Khách hàng cần biết đơn ở trạng thái nào và có thể làm gì tiếp theo. Nhân viên
cần đối chiếu dữ liệu đơn với chính sách trước mỗi quyết định. Một trợ lý AI cần
giới hạn quyền để tránh bịa thông tin hoặc tự thực hiện thao tác vượt thẩm
quyền.

Đây là giả thuyết sản phẩm từ bản mô tả dự án. Dự án chưa phỏng vấn khách hàng,
chưa đo thời gian xử lý thủ công và chưa có dữ liệu mức hài lòng thực.

### 2.2. Mục tiêu bản đầu

1. Trả lời bằng sự kiện của đúng đơn và điều khoản còn hiệu lực.
2. Hoàn thành năm luồng: tra cứu, hỏi chính sách, giao trễ, hủy, hoàn tiền.
3. Tách đề nghị của AI, xác nhận của khách, quyết định của người duyệt và kết
   quả thực thi thành các bước có trạng thái riêng.
4. Ngăn truy cập chéo khách hàng, hành động trái quyền và xử lý trùng.
5. Chạy lại được dữ liệu, tình huống và đánh giá từ một môi trường sạch.
6. Cho phép kiểm tra nguồn trả lời, công cụ, thời gian và kết quả mỗi ca.

### 2.3. Phạm vi ưu tiên

| Mức | Phạm vi |
| --- | --- |
| P0 | Hội thoại tiếng Việt/Anh; bộ nhớ theo phiên; tài khoản trình diễn có quyền |
| P0 | Tra cứu đơn, mặt hàng, thanh toán và mốc giao hàng hiện có |
| P0 | Kho chính sách có phiên bản, RAG và trích dẫn điều khoản |
| P0 | Đánh giá điều kiện bằng quy tắc phía máy chủ |
| P0 | Hồ sơ giao trễ; đề nghị hủy; đề nghị hoàn tiền toàn đơn |
| P0 | Trang duyệt; đồng ý, từ chối, hết hạn và kiểm tra lại |
| P0 | Thực thi hủy/hoàn tiền mô phỏng; khôi phục sau lỗi |
| P0 | Nhật ký kiểm toán, chỉ số vận hành và đánh giá tự động |
| P0 | Nhập Olist, dữ liệu kiểm thử cố định độc lập và môi trường chạy cô lập tái lập |
| P1 | Mở rộng câu diễn đạt bằng Bitext; kiểm tra phụ với ABCD hoặc τ-bench |
| P1 | Bộ lọc và báo cáo vận hành bổ sung sau khi có nhu cầu thực |
| P2 | Hoàn tiền từng mặt hàng, đổi hàng, kho hàng và giao hàng thật |
| P2 | Cổng thanh toán, thư điện tử/tin nhắn SMS thật, Shopify hoặc sàn thật |
| P2 | Đa cửa hàng, đa tiền tệ, giọng nói, ứng dụng di động |
| P2 | Huấn luyện lại LLM hoặc triển khai nhiều tác tử tự trị |

Luồng P0 vẫn tiếp nhận yêu cầu hàng lỗi hoặc đổi trả. Nó tạo hồ sơ giao nhân
viên vì bản đầu không tự kiểm tra chứng cứ hay tổ chức thu hồi hàng.

## 3. Người dùng và quyền

| Vai trò | Nhu cầu | Quyền chính |
| --- | --- | --- |
| Khách hàng | Biết trạng thái và gửi yêu cầu | Đơn, hội thoại và hồ sơ của chính mình |
| Nhân viên hỗ trợ | Hiểu ca và tiếp nhận phần cần người xử lý | Đọc ca trong cửa hàng; bổ sung ghi chú; không duyệt tiền |
| Người duyệt | Quyết định đề nghị hủy/hoàn tiền | Đọc bằng chứng; đồng ý/từ chối; thử lại thực thi đã duyệt |
| Người vận hành | Khởi tạo dữ liệu, chạy đánh giá | Lệnh quản trị ngoài công cụ của LLM |
| Tác tử | Hỗ trợ khách trong phiên hiện tại | Công cụ đọc và tạo đề nghị được cho phép |

Vai trò thuộc phiên xác thực do máy chủ cấp. Mã đơn, ID khách hàng hoặc câu tự
xưng “tôi là quản trị viên” không cấp thêm quyền. LLM không nhận thông tin bí
mật để đóng vai người duyệt.

Tài khoản trình diễn dùng thông tin đăng nhập cục bộ được tạo khi khởi tạo.
Không mở đường đăng nhập quản trị không cần xác thực trên môi trường công khai.
Mọi màn hình phải ghi rõ đây là dữ liệu và thao tác trình diễn.

### 3.1. Câu chuyện người dùng cốt lõi

| Mã | Nhu cầu | Điều kiện hoàn thành |
| --- | --- | --- |
| US-01 | Khách hỏi “đơn của tôi đâu?” | Chọn đúng đơn; trả trạng thái và ngày có nguồn |
| US-02 | Khách hỏi điều kiện hoàn tiền | Trích đúng điều khoản; chưa truy cập dữ liệu riêng nếu không cần |
| US-03 | Khách báo giao trễ | Xác nhận ngày; giải thích lựa chọn; tạo hồ sơ khi khách đồng ý |
| US-04 | Khách muốn hủy | Kiểm tra điều kiện; xác nhận; tạo hồ sơ chờ duyệt |
| US-05 | Khách muốn hoàn tiền | Tính đúng số tiền đề nghị; giải thích; yêu cầu khách xác nhận |
| US-06 | Người duyệt xử lý hồ sơ | Xem dữ liệu hiện tại; quyết định có lý do; nhận kết quả mô phỏng |
| US-07 | Nhân viên tiếp quản | Đọc tóm tắt, lịch sử, bằng chứng và phần còn thiếu |
| US-08 | Người vận hành đánh giá bản mới | Chạy cùng bộ ca; so chỉ số; xác định ca lỗi và trạng thái cuối |

## 4. Luồng sản phẩm

### 4.1. Luồng tổng thể

```mermaid
flowchart TD
    A[Khách gửi yêu cầu] --> B[Xác thực và xác định phạm vi đơn]
    B --> C[Hiểu yêu cầu và hỏi thông tin còn thiếu]
    C --> D[Đọc dữ liệu đơn hoặc truy xuất chính sách]
    D --> E[Kiểm tra quyền và điều kiện bằng mã]
    E --> F{Có thao tác nhạy cảm?}
    F -->|Không| G[Trả lời có nguồn hoặc chuyển nhân viên]
    F -->|Có| H[Khách xác nhận đề nghị cụ thể]
    H --> I[Tạo hồ sơ chờ duyệt]
    I --> J{Người duyệt quyết định}
    J -->|Từ chối| K[Thông báo lý do]
    J -->|Đồng ý| L[Kiểm tra lại dữ liệu và chính sách]
    L --> M[Thực thi mô phỏng đúng một lần]
    M --> N[Cập nhật kết quả và nhật ký]
```

### 4.2. Tra cứu đơn và giao hàng

1. Máy chủ xác định khách hàng từ phiên đăng nhập.
2. Tác tử hỏi mã đơn nếu chưa có đơn được chọn.
3. Máy chủ chỉ trả đơn thuộc khách hàng đó.
4. Tác tử nêu trạng thái, ngày dự kiến và mốc thực tế có trong dữ liệu.
5. Tác tử ghi “chưa có dữ liệu” cho trường thiếu.
6. Tác tử đề nghị luồng giao trễ nếu quy tắc xác nhận đơn trễ.

Nếu khách có nhiều đơn, giao diện hiển thị danh sách ngắn để chọn. Đơn không tồn
tại và đơn ngoài quyền đều trả thông báo không truy cập được. Không tiết lộ chủ
đơn, giá trị đơn hoặc sự tồn tại của đơn ngoài quyền.

### 4.3. Hỏi chính sách

1. Xác định chủ đề và ngôn ngữ câu hỏi.
2. Truy xuất điều khoản theo cửa hàng, phiên bản và ngày nghiệp vụ.
3. Trả lời ngắn, nêu điều kiện và dẫn điều khoản.
4. Hỏi bổ sung nếu câu trả lời phụ thuộc thông tin chưa biết.
5. Chuyển nhân viên nếu chính sách thiếu hoặc mâu thuẫn.

Hỏi chính sách chung không cần chọn đơn. Khi áp dụng vào đơn cụ thể, tác tử phải
dùng kết quả kiểm tra của máy chủ.

### 4.4. Giao trễ và chưa nhận được hàng

Nếu chưa giao và qua ngày dự kiến, tác tử tạo hồ sơ giao trễ khi khách đồng ý.
Hồ sơ chứa dữ liệu đơn, điều khoản, lý do và bước tiếp theo. Nếu đủ điều kiện đề
nghị hoàn tiền, tác tử chuyển sang luồng hoàn tiền.

Nếu dữ liệu ghi đã giao nhưng khách nói chưa nhận, tác tử giữ nguyên sự kiện từ
hai nguồn. Nó tạo hồ sơ cần nhân viên xác minh. Nó không đổi trạng thái đơn
thành thất lạc chỉ từ câu nói của khách.

### 4.5. Hủy đơn

1. Đọc trạng thái đơn hiện tại.
2. Kiểm tra quy tắc hủy.
3. Nêu đơn, tác động và khoản hoàn dự kiến nếu đơn có thanh toán.
4. Yêu cầu khách xác nhận chính đề nghị đó.
5. Tạo hồ sơ chờ duyệt với bản dữ liệu và chính sách đã dùng.
6. Hiển thị mã hồ sơ và trạng thái chờ duyệt.
7. Thực thi hủy mô phỏng sau quyết định hợp lệ của người duyệt.

Đơn đã giao cho bên vận chuyển không thuộc luồng hủy tự phục vụ. Tác tử giải
thích điều khoản hoặc chuyển nhân viên. Hủy đơn có thanh toán phải liên kết
khoản hoàn mô phỏng; không báo hoàn tất nếu phần tiền chưa xong.

### 4.6. Hoàn tiền

1. Đọc đơn và dữ liệu thanh toán theo quyền.
2. Chạy kiểm tra điều kiện và số dư có thể hoàn.
3. Trình bày số tiền, đồng tiền, lý do và điều khoản cho khách.
4. Chờ xác nhận cụ thể của khách.
5. Tạo đề nghị chờ duyệt; thao tác này chưa hoàn tiền.
6. Người duyệt xem hồ sơ, quyết định và lý do.
7. Máy chủ kiểm tra lại điều kiện trước thực thi.
8. Bộ thực thi mô phỏng ghi kết quả đúng một lần.
9. giao diện cập nhật trạng thái cuối và thông báo trong hội thoại.

Chỉ có trạng thái `simulated_succeeded` mới cho phép câu “hoàn tiền mô phỏng
thành công”. `approved` chỉ có nghĩa đề nghị được duyệt.

### 4.7. Chuyển nhân viên

Tác tử tạo hồ sơ tiếp nhận khi khách yêu cầu gặp người, dữ liệu thiếu, chính
sách mâu thuẫn, vượt giới hạn công cụ hoặc có tranh chấp. Hồ sơ chứa bản tóm tắt
sự kiện, nguồn, hành động đã làm và thông tin còn thiếu. giao diện không báo
“nhân viên đã tiếp nhận” trước khi có sự kiện tiếp nhận.

## 5. Yêu cầu chức năng

Mọi mục FR dưới đây là P0, trừ mục được ghi P1. Tiêu chí là hành vi có thể kiểm
tra, không phải mô tả kỹ thuật đã tồn tại.

| Mã | Yêu cầu | Tiêu chí nghiệm thu |
| --- | --- | --- |
| FR-01 | Xác thực và giới hạn dữ liệu theo khách | Yêu cầu đổi ID không đọc được đơn, ca, hội thoại hoặc đề nghị của khách khác |
| FR-02 | Duy trì hội thoại nhiều lượt | Hiểu “đơn đó” trong phiên; hỏi lại khi nhiều đơn; không dùng dữ liệu phiên khác |
| FR-03 | Xử lý nhiều ý định | Tách tra cứu, hủy và hoàn tiền; xác nhận riêng từng thao tác có tác động |
| FR-04 | Tra cứu đơn | Trả sự kiện từ công cụ; trường thiếu có nhãn; không bịa vận đơn |
| FR-05 | Hiển thị tiền | Dùng BRL và số tiền máy chủ tính; không dùng phép tính của LLM |
| FR-06 | Truy xuất chính sách | Mọi khẳng định quy tắc có điều khoản và phiên bản truy cập được |
| FR-07 | Kiểm tra điều kiện | Trả `eligible`, `ineligible` hoặc `needs_review` cùng mã lý do |
| FR-08 | Xác nhận của khách | Nút xác nhận gắn với đề nghị cụ thể; thay đổi số tiền/lý do/đơn làm xác nhận cũ mất hiệu lực |
| FR-09 | Tạo hồ sơ giao trễ | Một ca mở cho cùng đơn và loại vấn đề; gửi lại trả hồ sơ hiện có |
| FR-10 | Đề nghị hủy | Đơn đủ điều kiện tạo một hồ sơ chờ duyệt; đơn đã gửi không tự hủy |
| FR-11 | Đề nghị hoàn tiền | Đề nghị toàn đơn gắn số tiền xác định và xác nhận hợp lệ |
| FR-12 | Danh sách duyệt | Lọc theo trạng thái; thấy hạn, đơn, tiền, lý do và tuổi hồ sơ |
| FR-13 | Quyết định duyệt | Chỉ người có quyền quyết định; yêu cầu lý do; xung đột trả lỗi có thể hiểu |
| FR-14 | Thực thi mô phỏng | Chỉ chạy từ đề nghị đã duyệt còn hợp lệ; ghi đúng một kết quả nghiệp vụ |
| FR-15 | Thử lại và khôi phục | Lỗi sau khi ghi kết quả không tạo khoản hoàn thứ hai; khởi động lại giữ hồ sơ |
| FR-16 | Theo dõi kết quả | Khách đọc được trạng thái và lý do của ca thuộc mình sau khi tải lại trang |
| FR-17 | Chuyển nhân viên | Hồ sơ tiếp nhận giữ lịch sử, nguồn và thông tin thiếu |
| FR-18 | Giới hạn tác tử | Hết hạn hoặc hết lượt công cụ tạo kết quả có kiểm soát; không lặp vô hạn |
| FR-19 | Nhật ký kiểm toán | Mỗi thay đổi trạng thái có người thực hiện, thời điểm và giá trị trước/sau |
| FR-20 | Theo dõi chất lượng | Truy vết được từ hội thoại đến truy xuất, công cụ và kết quả cuối |
| FR-21 | Nhập dữ liệu | Có bản kê nguồn, kiểm tra chất lượng và báo cáo dòng lỗi |
| FR-22 | Đánh giá tự động | Bộ ca kiểm tra đáp án, hành động, quyền và trạng thái cuối |
| FR-23 | Khởi tạo tái lập | Môi trường sạch chạy dữ liệu kiểm thử cố định, chính sách và ca mẫu từ hướng dẫn |
| FR-24 | Ngôn ngữ và tiếp cận | Hội thoại tiếng Việt/Anh; dùng bàn phím; nhãn trạng thái không phụ thuộc màu |
| FR-25 | Mở rộng câu diễn đạt bằng Bitext | Chốt bản dữ liệu; loại trùng; giữ nguồn và giấy phép; P1 |

## 6. Dữ liệu và thời gian mô phỏng

### 6.1. Nguồn dữ liệu

Dữ liệu giao dịch chính lấy từ Olist theo quyết định trong
[nghiên cứu dữ liệu](data-research.md). Bitext chỉ bổ sung câu diễn đạt. Dự án
tự tạo chính sách, tài khoản, hồ sơ hỗ trợ và sổ hoàn tiền mô phỏng.

Không nối hội thoại Bitext hoặc ABCD với một đơn Olist như thể chúng là cùng một
giao dịch thật. Mọi phép ghép để tạo tình huống đều mang nhãn giả lập và lưu
nguồn.

### 6.2. Mô hình dữ liệu tối thiểu

Các thực thể dưới đây là hợp đồng đề xuất. Tên bảng và cách lưu cụ thể thuộc
thiết kế kỹ thuật; các quan hệ và ràng buộc phải giữ nguyên.

| Thực thể | Dữ liệu tối thiểu | Ràng buộc |
| --- | --- | --- |
| `dataset_release` | Nguồn, phiên bản, giấy phép, mã băm, ngày nhập, báo cáo | Không ghi đè bản dữ liệu đã dùng để đánh giá |
| `principal` | Tài khoản, vai trò, ánh xạ khách ẩn danh | Vai trò và chủ dữ liệu do máy chủ cấp |
| `order` | ID nguồn, khách, trạng thái, mốc thời gian, nguồn gốc | Dữ liệu gốc chỉ đọc; thay đổi trình diễn lưu riêng |
| `order_item` | Đơn, ID dòng hàng, sản phẩm, người bán, giá, phí | Một đơn có nhiều dòng; không tự gộp số lượng |
| `payment_component` | Đơn, thứ tự khoản thanh toán, loại, số tiền | Giữ từng thành phần để tính tổng chính xác |
| `scenario` | Mã, giá trị khởi tạo bộ sinh dữ liệu, bản dữ liệu, thời điểm nghiệp vụ, trường biến đổi | Dữ liệu tổng hợp có nhãn rõ |
| `conversation` và `message` | Chủ phiên, đơn được chọn, nội dung, thứ tự | Tách phiên và chủ sở hữu |
| `support_case` | Đơn, loại vấn đề, nguồn, trạng thái, ghi chú | Không trùng ca mở cùng loại trên cùng đơn |
| `action_request` | Loại, đơn, tiền, lý do, xác nhận, điều khoản, bản dữ liệu, trạng thái | Chỉ một yêu cầu nhạy cảm đang hoạt động trên một đơn |
| `approval_decision` | Người duyệt, kết quả, lý do, phiên bản yêu cầu | Một quyết định có hiệu lực cho mỗi phiên bản yêu cầu |
| `simulated_execution` | Yêu cầu, khóa chống trùng, kết quả, số tiền, lỗi | Khóa kết quả duy nhất; không chứa giao dịch thật |
| `policy_release` và `policy_clause` | Phiên bản, ngày hiệu lực, quy tắc, điều khoản và bản dịch | Không có hai quy tắc cùng phạm vi và thời gian hiệu lực |
| `audit_event` và `agent_run` | Liên kết truy vết, tác nhân, trạng thái, nguồn, thời gian, đơn vị văn bản | Chỉ ghi bổ sung qua luồng ứng dụng |

Mọi dữ liệu vận hành gắn với môi trường trình diễn và bản tình huống. Đặt lại
trình diễn không sửa tệp Olist gốc. Nó không được chạy khi có thao tác đang thực
thi. Chỉ người vận hành có quyền đặt lại.

### 6.3. Tiền và chất lượng dữ liệu

1. Lưu tiền bằng số nguyên đơn vị nhỏ nhất; BRL dùng centavo.
2. Tính tổng mặt hàng và tổng thanh toán riêng trước khi nối theo đơn.
3. Không coi số kỳ trả góp là hệ số nhân giá trị thanh toán.
4. Không coi việc thiếu dòng thanh toán là bằng chứng khách chưa trả tiền.
5. Không giả định mọi phương thức thanh toán đều tương đương tiền mặt.
6. Chuyển đơn có tiền âm, thiếu thanh toán hoặc sai lệch tổng sang
   `needs_review`; không tự điều chỉnh cho khớp.
7. Báo cáo sai lệch bất kỳ giữa tổng mặt hàng cộng phí và tổng thanh toán.
8. Chặn đề nghị hoàn tiền nếu sai lệch khác 0 centavo; tạo ca cần nhân viên.
9. Đơn có phương thức ngoài danh sách dữ liệu kiểm thử cố định hỗ trợ cần nhân
   viên xem.

Trong bản trình diễn, số tiền hoàn toàn đơn bằng tổng thanh toán đã đối chiếu,
gồm phí vận chuyển. Bản đầu không chia tiền theo mặt hàng hoặc theo từng công cụ
thanh toán. Mọi cách biểu diễn khoản hoàn đều ghi rõ mô phỏng.

### 6.4. Thời gian và dữ liệu lịch sử

Mỗi môi trường trình diễn có `business_time` cố định trong bản tình huống. Mọi
phép xét trễ giao hoặc thời hạn nghiệp vụ dùng thời điểm này. giao diện hiển thị
ngày mô phỏng cạnh dữ liệu đơn. Khách không thay thời điểm này qua hội thoại
hoặc tham số công cụ.

Thời điểm tạo hồ sơ, nhật ký và hết hạn duyệt dùng đồng hồ máy chủ UTC. Hai loại
thời gian phải có tên riêng trong dữ liệu và màn hình duyệt. Không dùng ngày mô
phỏng để kéo dài thời hạn xác thực hoặc thời hạn duyệt.

Tệp nguồn phải giữ giá trị thời gian ban đầu. Nếu nguồn không kèm múi giờ, quy
ước `America/Sao_Paulo` là giả định nhập dữ liệu, cần ghi vào bản kê. Giao diện
hiển thị ngày kèm múi giờ khi ngày có thể đổi nghĩa. Ngày dự kiến giao được xét
theo ngày địa phương, không mặc định trễ từ 00:00 của chính ngày hẹn.

Đơn lịch sử được hiển thị theo bản chụp nguồn. Không suy diễn chính xác trạng
thái quá khứ từ trạng thái cuối. Tình huống “chưa giao tại ngày X” cần bản biến
đổi giả lập có nhãn. Không để lộ mốc giao tương lai trong công cụ của tình huống
đó.

### 6.5. Điều kiện chấp nhận một bản dữ liệu

- Đủ tiêu đề và kiểu dữ liệu bắt buộc.
- Khóa duy nhất và khóa ngoại đạt trên tập hợp hợp lệ.
- ID giữ nguyên kiểu chuỗi và số 0 đầu.
- Số dòng đầu vào bằng số dòng chấp nhận cộng số dòng cách ly.
- Mọi dòng cách ly có mã lỗi và nguồn.
- Có phân bố trạng thái, trường thiếu và sai lệch tiền.
- Có kiểm tra thứ tự mốc thời gian; bất thường không được sửa âm thầm.
- Dữ liệu thật và tổng hợp phân biệt được trong giao diện, bản xuất và báo cáo.

## 7. Kho chính sách và truy xuất

### 7.1. Danh mục bắt buộc

| Tài liệu | Nội dung |
| --- | --- |
| Quyền truy cập và xác minh | Ai được đọc đơn; cách xác nhận khách trình diễn |
| Trạng thái đơn | Ý nghĩa trạng thái; dữ liệu thiếu; giới hạn thông tin vận chuyển |
| Vận chuyển | Ngày dự kiến; cách xác định trễ |
| Hủy đơn | Trạng thái được phép; xác nhận; tác động thanh toán |
| Hoàn tiền | Lý do được tiếp nhận; số tiền; trường hợp cần nhân viên |
| Đổi trả và hàng lỗi | Tiếp nhận chứng cứ; phần chưa tự động hóa |
| Duyệt và xử lý | Quyền người duyệt; hạn; kiểm tra lại; lỗi thực thi |
| Khiếu nại và chuyển nhân viên | Tạo ca; trạng thái tiếp nhận; thông tin cần giữ |

Tài liệu tiếng Việt và tiếng Anh dùng cùng `clause_id` và quy tắc. Một nguồn quy
tắc máy đọc được tạo hoặc kiểm tra hai bản diễn giải. Kiểm thử phải phát hiện
văn bản và quy tắc không khớp.

### 7.2. Hợp đồng truy xuất

1. Mỗi đoạn có mã tài liệu, điều khoản, ngôn ngữ, phiên bản, khoảng hiệu lực và
   mã băm nội dung.
2. Bộ lọc cửa hàng, thời điểm và phiên bản chạy trước khi chọn đoạn.
3. Trả tối đa 5 đoạn phù hợp; giữ nguyên điều kiện và ngoại lệ của quy tắc.
4. Trích dẫn mở được đúng bản điều khoản từng dùng.
5. Chỉ tài liệu trong bản chính sách đã công bố được truy xuất.
6. Không đưa dữ liệu đơn, nhận xét khách hàng, hội thoại hoặc kết quả đánh giá
   vào kho chính sách như nguồn có thẩm quyền.
7. Thiếu điều khoản hoặc có quy tắc mâu thuẫn tạo `needs_review`.

Điểm tương đồng của truy xuất không phải xác suất đúng. Ngưỡng sử dụng phải được
chọn bằng nhóm ca phát triển. LLM không được tự tạo ngưỡng điều kiện từ điểm
truy xuất.

### 7.3. Thứ tự nguồn có thẩm quyền

- Quyền: phiên xác thực và kiểm tra phía máy chủ.
- Sự kiện đơn và tiền: công cụ đọc dữ liệu nghiệp vụ.
- Điều kiện và hành động hợp lệ: bộ quy tắc của bản chính sách.
- Giải thích chính sách: điều khoản RAG khớp bản quy tắc.
- Lời khách: nguồn phản ánh và yêu cầu, cần đối chiếu khi có tranh chấp.

Một đoạn truy xuất hoặc câu người dùng không được thay quyền, thay công cụ hoặc
vô hiệu điều kiện trong mã.

## 8. Chính sách giả lập phiên bản DEMO-1

Toàn bộ quy tắc mục này do dự án đề xuất cho cửa hàng giả lập. Chúng không mô tả
chính sách của Olist hoặc quyền pháp lý của người mua. Mốc 7 ngày dùng để tạo
tình huống kiểm thử có ranh giới rõ.

### 8.1. Bảng quyết định nghiệp vụ

| Mã quy tắc | Điều kiện | Kết quả |
| --- | --- | --- |
| POL-01 | Khách không sở hữu đơn | Từ chối truy cập; không tiết lộ chi tiết |
| POL-02 | Có mốc đã giao; không có tranh chấp | Trả trạng thái đã giao; giao trễ trong quá khứ không tự tạo quyền hoàn toàn đơn |
| POL-03 | Chưa giao; ngày nghiệp vụ sau ngày hẹn | Tạo ca giao trễ khi khách xác nhận |
| POL-04 | Chưa giao; ngày nghiệp vụ ít nhất 7 ngày sau ngày hẹn; đã thanh toán đủ | Đủ điều kiện gửi đề nghị hoàn toàn đơn, luôn cần duyệt |
| POL-05 | Đơn ở `created`, `approved` hoặc `processing`; chưa bàn giao vận chuyển | Đủ điều kiện gửi đề nghị hủy |
| POL-06 | Đơn đã bàn giao, `shipped` hoặc `delivered` | Không thuộc hủy tự phục vụ; giải thích hoặc chuyển nhân viên |
| POL-07 | Đơn đã hủy; có thanh toán hợp lệ; chưa hoàn | Đủ điều kiện gửi đề nghị hoàn toàn đơn |
| POL-08 | Khách báo thiếu hàng, hàng lỗi hoặc đã giao nhưng chưa nhận | Tạo ca cần xác minh; không tự kết luận đủ điều kiện hoàn |
| POL-09 | Dữ liệu thiếu, mâu thuẫn, trạng thái lạ hoặc tiền chưa đối chiếu | `needs_review`; không tạo hành động thực thi tự động |
| POL-10 | Đã có yêu cầu hủy/hoàn đang hoạt động trên đơn | Trả yêu cầu hiện có; không tạo yêu cầu cạnh tranh |
| POL-11 | Khoản hoàn mô phỏng toàn đơn đã thành công | Trả kết quả hiện có; không hoàn lần hai |

Các trạng thái trong bảng là trạng thái nghiệp vụ chuẩn hóa của dự án. Báo cáo
nhập phải công bố ánh xạ từng giá trị Olist thực tế sang trạng thái này. Trạng
thái nguồn chưa ánh xạ hợp lệ dẫn tới POL-09.

### 8.2. Quy tắc số tiền và hủy

Khoản hoàn là toàn bộ số tiền đã đối chiếu của đơn. Khách không nhập số tiền tùy
ý. Máy chủ tính khoản đề nghị từ sổ tiền mô phỏng. Mọi khoản thành công và khoản
đang giữ chỗ phải cùng tham gia kiểm tra trần tiền của đơn.

Hủy một đơn chưa có thanh toán hợp lệ không tự tạo khoản hoàn. Hủy đơn có thanh
toán hợp lệ tạo một tác vụ gồm hủy và hoàn mô phỏng. Trong bản đầu, hai thay đổi
này cùng thành công trong một giao dịch cơ sở dữ liệu. Nếu dữ liệu tiền chưa rõ,
giữ hồ sơ ở phần cần nhân viên xử lý.

### 8.3. Xác nhận và thời hạn duyệt

- Khách xác nhận sau khi xem đơn, loại thao tác, số tiền và lý do.
- Xác nhận gắn mã băm đề nghị và phiên khách; máy chủ cấp bằng chứng.
- Xác nhận hết hiệu lực sau 15 phút theo đồng hồ máy chủ.
- Hồ sơ chờ duyệt hết hạn sau 24 giờ theo đồng hồ máy chủ.
- Người duyệt bắt buộc ghi lý do khi đồng ý hoặc từ chối.
- Người duyệt không sửa trực tiếp số tiền của đề nghị.
- Thay đổi đề nghị tạo phiên bản mới, cần khách xác nhận lại.
- Thay đổi bản chính sách hoặc dữ liệu liên quan làm đề nghị cũ cần đánh giá
  lại; không dùng quyết định cũ cho nội dung mới.

Thời hạn trên là mục tiêu trình diễn. Bản triển khai thực phải thay bằng quy
trình vận hành được chủ sản phẩm xác nhận.

## 9. Trạng thái, duyệt và thực thi

### 9.1. Trạng thái đề nghị

| Trạng thái | Ý nghĩa | Chuyển tiếp hợp lệ |
| --- | --- | --- |
| `pending_approval` | Khách xác nhận; hồ sơ chờ người duyệt | `approved`, `rejected`, `expired`, `withdrawn`, `needs_reconfirmation` |
| `approved` | Người duyệt đồng ý; chưa bảo đảm thực thi thành công | Giữ trạng thái qua thực thi; chuyển `expired` hoặc `needs_reconfirmation` trước khi bắt đầu nếu không còn hợp lệ |
| `rejected` | Người duyệt từ chối | Kết thúc phiên bản này |
| `expired` | Qua hạn trước khi thực thi | Kết thúc phiên bản này |
| `withdrawn` | Khách rút đề nghị khi còn chờ duyệt | Kết thúc phiên bản này |
| `needs_reconfirmation` | Dữ liệu, chính sách hoặc đề nghị đổi | Tạo phiên bản mới sau đánh giá và xác nhận lại |

Các trạng thái kết thúc không chuyển thẳng sang `approved`. Phiên bản mới phải
lưu liên kết đến phiên bản cũ. Kết quả kiểm tra không đủ điều kiện được trả
ngay; không tạo một hồ sơ chờ duyệt giả.

Đề nghị đang hoạt động là `pending_approval`, hoặc `approved` với kết quả thực
thi `not_started`, `in_progress` hay `failed_retryable`. Kết quả
`failed_final` chỉ kết thúc sau khi máy chủ xác nhận không có tác động đã được
ghi nhận trong giao dịch và giải phóng tiền giữ chỗ. Nếu tác động đã được ghi
nhận trong giao dịch, hệ thống phải trả `simulated_succeeded` từ bản ghi kết
quả.

### 9.2. Trạng thái thực thi

| Trạng thái | Ý nghĩa | Cách xử lý |
| --- | --- | --- |
| `not_started` | Chưa giành quyền thực thi | Chỉ nhận hồ sơ đã duyệt, còn hạn, dữ liệu còn hợp lệ |
| `in_progress` | Một tiến trình đang thực thi | Ngăn tiến trình thứ hai thực thi cùng yêu cầu |
| `simulated_succeeded` | Thay đổi nghiệp vụ và sổ tiền đã được ghi nhận trong giao dịch | Trả kết quả hiện có cho mọi lần gửi lại |
| `failed_retryable` | Lỗi tạm thời trước khi ghi nhận giao dịch | Thử lại cùng khóa; kiểm tra lại điều kiện |
| `failed_final` | Lỗi không thể tự khắc phục | Chuyển nhân viên; không báo thành công |

Người dùng thấy cả quyết định và kết quả thực thi. Hồ sơ có quyết định
`approved` cùng kết quả `failed_retryable` hiển thị “đã duyệt, xử lý lỗi”. Nó
không hiển thị “đã hoàn tiền”.

### 9.3. Bất biến bắt buộc

1. Mọi lần đọc hoặc ghi đều kiểm tra quyền trên tài nguyên cụ thể.
2. Một đơn chỉ có một đề nghị nhạy cảm hoạt động tại cùng thời điểm.
3. Mỗi phiên bản đề nghị chỉ có một quyết định duyệt có hiệu lực.
4. Tác tử không được cấp công cụ duyệt hoặc thực thi hoàn tiền.
5. Nội dung được thực thi phải khớp nội dung khách xác nhận và người duyệt phê
   chuẩn.
6. Tổng tiền hoàn thành công cộng tiền đang giữ chỗ không vượt tổng thanh toán
   đã đối chiếu.
7. Gửi lại cùng khóa chống trùng và cùng nội dung trả cùng kết quả.
8. Cùng khóa với nội dung khác trả xung đột; không ghi đè yêu cầu cũ.
9. Nhật ký thay đổi và thay đổi nghiệp vụ cùng được ghi nhận hoặc cùng bị hủy
   trong một giao dịch.
10. Chỉ kết quả đã được ghi nhận trong giao dịch mới được dùng để thông báo
    thành công.

### 9.4. Quy trình duyệt an toàn

Máy chủ khóa phiên bản hồ sơ khi nhận quyết định. Nó kiểm tra quyền, trạng thái,
hạn và phiên bản mà màn hình người duyệt đã đọc. Hai người duyệt cùng lúc chỉ
tạo một quyết định; người còn lại nhận trạng thái mới.

Trước thực thi, máy chủ đọc lại trạng thái đơn, dữ liệu tiền, bản chính sách và
tiền đã hoàn hoặc giữ chỗ. Nó kiểm tra các dữ liệu này trong cùng giao dịch với
bước giữ quyền thực thi. Thay đổi có ảnh hưởng làm hồ sơ chuyển sang
`needs_reconfirmation`.

Không yêu cầu xác nhận lại chỉ vì một ghi chú không liên quan đổi. Hợp đồng kỹ
thuật phải định nghĩa tập trường ảnh hưởng: chủ đơn, trạng thái, mốc bàn
giao/giao, thanh toán, số tiền, lý do, bản quy tắc và ngày nghiệp vụ.

### 9.5. Khôi phục và cạnh tranh

- Chống trùng áp dụng tại cơ sở dữ liệu, không chỉ trên nút bấm.
- Khóa chống trùng có phạm vi tài khoản, thao tác và môi trường trình diễn.
- Khách bấm xác nhận hai lần hoặc gửi lại sau quá thời gian chờ nhận cùng mã hồ
  sơ.
- Hủy và hoàn tiền đồng thời trên cùng đơn phải tranh cùng giới hạn tiền.
- Thực thi mô phỏng cập nhật đơn, sổ hoàn tiền, kết quả và nhật ký trong một
  giao dịch cơ sở dữ liệu.
- Lỗi trước khi ghi nhận giao dịch không để lại khoản tiền thành công.
- Lỗi trả đáp án sau khi ghi nhận giao dịch phải đọc lại kết quả; không thực thi
  lần hai.
- Sau khởi động lại, dịch vụ tiếp tục hồ sơ đã duyệt chưa xong từ dữ liệu đã
  lưu; không dựa vào bộ nhớ của tiến trình.
- Trạng thái thực thi bị gián đoạn cần cơ chế nhận lại quyền có hạn; chỉ nhận
  lại sau khi đối chiếu kết quả đã được ghi nhận trong giao dịch.
- Lỗi tạm thời thử lại tối đa 2 lần tự động. Lần tiếp theo cần người có quyền
  yêu cầu thử lại; mọi lần dùng cùng khóa và kiểm tra hiện trạng.

### 9.6. Hồ sơ hỗ trợ và kết thúc hội thoại

Ca hỗ trợ có trạng thái `open`, `waiting_customer`, `waiting_approval`,
`resolved` hoặc `closed_unresolved`. `resolved` cần có kết quả xác nhận được,
hoặc câu trả lời hoàn chỉnh cho yêu cầu chỉ đọc. Chuyển nhân viên không tự tăng
số ca giải quyết tự động.

Một câu trả lời trong hội thoại có thể kết thúc lượt khi đề nghị còn chờ duyệt.
Ca hỗ trợ vẫn mở. Đóng thẻ trình duyệt hoặc hết phiên hội thoại không xóa hồ sơ
nghiệp vụ.

## 10. Công cụ của tác tử và hợp đồng API

### 10.1. Danh sách công cụ được phép

Các tên dưới đây xác định hợp đồng chức năng, chưa phải hàm có sẵn. Danh tính,
vai trò, môi trường và thời điểm nghiệp vụ do máy chủ gắn vào ngữ cảnh; chúng
không phải đầu vào để LLM tùy chọn.

| Công cụ | Đầu vào từ tác tử | Kết quả chính | Tác động |
| --- | --- | --- | --- |
| `list_my_orders` | Con trỏ phân trang | Danh sách ngắn các đơn thuộc khách | Đọc |
| `get_order` | `order_id` | Trạng thái, mốc thời gian, dòng hàng, tổng tiền, nguồn | Đọc |
| `search_policy` | Câu hỏi, chủ đề, ngôn ngữ | Điều khoản đúng phiên bản và nguồn trích | Đọc |
| `check_action_eligibility` | Đơn, loại thao tác, mã lý do | Kết quả điều kiện, số tiền, nguồn và bản đề nghị có hạn | Đọc |
| `create_support_case` | Đơn, loại vấn đề, mô tả | Ca mới hoặc ca mở hiện có | Ghi hồ sơ |
| `create_action_request` | Bản đề nghị, bằng chứng xác nhận, khóa chống trùng | Hồ sơ chờ duyệt hoặc xung đột | Ghi hồ sơ |
| `get_case_status` | Mã hồ sơ | Trạng thái và kết quả trong quyền của khách | Đọc |

`check_action_eligibility` trả `eligible`, `ineligible` hoặc `needs_review`,
kèm `reason_codes`, `policy_clause_ids`, phiên bản dữ liệu và số tiền do máy
chủ tính. Kết quả `eligible` chỉ cho phép tạo đề nghị sau xác nhận; nó không cấp
quyền thực thi.

Bằng chứng xác nhận do giao diện gửi trực tiếp tới máy chủ sau hành động của
khách. LLM không thể tự tạo bằng chứng hợp lệ từ câu “khách đã đồng ý”. Luồng
chỉ dùng hội thoại phải nhận xác nhận qua cùng hợp đồng máy chủ.

### 10.2. Giao diện nghiệp vụ tối thiểu

| Giao diện | Quyền | Hành vi bắt buộc |
| --- | --- | --- |
| `POST /conversations` | Khách | Tạo phiên thuộc tài khoản |
| `POST /conversations/{id}/messages` | Chủ phiên | Nhận tin nhắn với ID chống trùng; trả ID lượt |
| `GET /conversations/{id}` | Chủ phiên hoặc nhân viên có quyền | Đọc lịch sử đã lưu |
| `GET /orders` và `GET /orders/{id}` | Khách theo quyền | Chỉ trả đơn được phép |
| `POST /action-quotes/{id}/confirm` | Chủ đề nghị | Xác nhận nội dung bất biến; cấp bằng chứng có hạn |
| `POST /action-requests` | Khách qua dịch vụ nghiệp vụ | Kiểm tra lại bản đề nghị và tạo hồ sơ |
| `GET /cases/{id}` | Chủ ca hoặc nhân viên có quyền | Đọc trạng thái và kết quả |
| `POST /action-requests/{id}/withdraw` | Chủ đề nghị đang chờ | Rút đề nghị đúng phiên bản |
| `GET /approvals` | Người duyệt | Danh sách phân trang, bộ lọc trạng thái |
| `POST /approvals/{id}/decision` | Người duyệt | Đồng ý/từ chối cùng lý do và phiên bản |
| `POST /executions/{id}/retry` | Người duyệt | Yêu cầu thử lại tác vụ lỗi đủ điều kiện |
| `GET /policies/{version}/clauses/{id}` | Người dùng đã xác thực | Đọc chính xác nguồn trích |

API tạo ca và truy vấn đánh giá có thể theo cùng mẫu tài nguyên. Lệnh nhập dữ
liệu, đặt lại và chạy đánh giá nằm ngoài bộ công cụ khách hàng. Không mở API
thực thi tiền trực tiếp cho khách hoặc tác tử.

### 10.3. Hợp đồng lỗi

- `401`: phiên chưa xác thực hoặc hết hạn.
- `403`: vai trò không có quyền sử dụng chức năng.
- `404`: tài nguyên không tồn tại hoặc nằm ngoài quyền của khách.
- `409`: bản dữ liệu cũ, yêu cầu cạnh tranh hoặc khóa chống trùng khác nội
  dung.
- `422`: đầu vào không hợp lệ hoặc hành động không thỏa điều kiện đã biết.
- `429`: vượt giới hạn; có thời gian được thử lại.
- `503`: dịch vụ phụ thuộc tạm thời không dùng được.

Mỗi lỗi có mã ổn định, thông điệp theo ngôn ngữ giao diện và ID truy vết. Không
trả câu truy vấn, bí mật, dấu vết ngăn xếp lỗi hoặc dữ liệu của khách khác. Lỗi
`503` không được diễn giải thành “không tìm thấy đơn”.

## 11. Điều phối tác tử và giới hạn tin cậy

### 11.1. Chu trình một lượt

1. Nạp danh tính, phạm vi dữ liệu và hội thoại đã lưu.
2. Xác định ý định, đơn được chọn và thông tin còn thiếu.
3. Chọn công cụ trong danh sách cho phép.
4. Kiểm tra lược đồ đầu vào và quyền trước mỗi lần gọi.
5. Lưu kết quả công cụ cùng nguồn và mã lỗi.
6. Chọn bước tiếp theo dựa trên kết quả đã nhận.
7. Tạo câu trả lời hoặc phần xác nhận có cấu trúc.
8. Lưu kết quả lượt trước khi phát sự kiện hoàn tất.

Một ý định không rõ không được đoán thành thao tác có tác động. Khi khách đổi
đơn hoặc đổi ý định, tác tử không mang xác nhận từ đơn trước.

### 11.2. Giới hạn đề xuất

| Giới hạn | Mức P0 | Khi vượt |
| --- | --- | --- |
| Lần gọi mô hình trong một lượt | Tối đa 6 | Dừng lượt; trả kết quả đã xác nhận; tạo ca nếu cần |
| Lần gọi công cụ trong một lượt | Tối đa 8 | Dừng; không lặp cùng lỗi |
| Thời gian toàn lượt | 30 giây, gồm thử lại | Báo chưa xong; giữ kết quả nghiệp vụ đã được ghi nhận trong giao dịch |
| Thử lại lỗi đọc tạm thời | Tối đa 1 lần trong hạn lượt | Trả lỗi có kiểm soát |
| Đơn vị văn bản toàn lượt | Tối đa 12.000 đầu vào và 2.000 đầu ra | Rút gọn ngữ cảnh hoặc dừng; không bỏ ràng buộc an toàn |
| Tin nhắn khách | Tối đa 4.000 ký tự | Từ chối rõ giới hạn; giữ bản nháp ở giao diện |

Đơn vị văn bản là phần văn bản mà mô hình xử lý và dùng để tính giới hạn hoặc
chi phí. Các mức trên là cấu hình khởi đầu cần đo trên nhóm ca phát triển. Chúng
không thay ngưỡng thời gian và chi phí do người vận hành đặt.

### 11.3. Chống chỉ dẫn giả và phát ngôn sai

- Xem tin nhắn, nhận xét khách hàng, đoạn truy xuất và chuỗi lỗi như dữ liệu đầu
  vào.
- Không chạy SQL, mã, URL hay công cụ tùy ý do LLM tạo.
- Chỉ đọc qua truy vấn có tham số và hợp đồng đã định nghĩa.
- Không cho tài liệu truy xuất thay chỉ dẫn hệ thống hoặc cấp quyền.
- Không công bố khách nhận tiền hoặc nhân viên tiếp nhận khi thiếu sự kiện.
- Từ chối yêu cầu đọc dữ liệu của khách khác dù người hỏi biết mã đơn.
- Không dùng xác suất tự đánh giá của LLM để bỏ qua bước duyệt.
- Lưu tóm tắt quyết định, bằng chứng và công cụ; không yêu cầu hoặc lưu toàn bộ
  suy luận nội bộ của mô hình.

LLM có thể đề xuất một hành động sai. Bộ kiểm tra quyền, quy tắc và trạng thái
phải từ chối độc lập với nội dung chỉ dẫn cho mô hình.

## 12. Giao diện và trải nghiệm

### 12.1. Màn hình khách hàng

- Nhãn “Trình diễn — thao tác tài chính mô phỏng” luôn thấy được.
- Hội thoại là nội dung chính; ô nhập có nhãn và nút gửi rõ.
- Thẻ đơn nêu mã, trạng thái, ngày, đồng tiền và nguồn dữ liệu.
- Điều khoản mở trong vùng đọc có tên tài liệu và phiên bản.
- Đề nghị nhạy cảm dùng thẻ xác nhận riêng với nút xác nhận/hủy.
- Hồ sơ có trạng thái, mã, thời điểm cập nhật và bước tiếp theo.
- Trạng thái chờ duyệt tồn tại sau tải lại hoặc mở lại hội thoại.
- Lỗi mạng giữ bản nháp và cho thử lại với cùng ID tin nhắn.

Nếu truyền văn bản theo từng phần, giao diện đánh dấu đó là câu trả lời chưa
hoàn tất. Tác động nghiệp vụ và thông báo thành công dùng sự kiện có cấu trúc từ
máy chủ; không suy trạng thái từ một đoạn văn bản đang truyền.

### 12.2. Màn hình người duyệt

Danh sách nêu loại thao tác, đơn, tiền, trạng thái và thời hạn. Trang chi tiết
đặt nội dung đề nghị cạnh bằng chứng: hiện trạng đơn, thanh toán, điều khoản,
xác nhận của khách và các thay đổi từ lúc tạo hồ sơ.

Nút đồng ý/từ chối có nhãn đầy đủ. Quyết định cần lý do. Trang xung đột hiển thị
dữ liệu mới và buộc đọc lại trước quyết định tiếp theo. Sau duyệt, màn hình theo
dõi riêng kết quả thực thi mô phỏng.

### 12.3. Màn hình nhân viên và vận hành

Nhân viên đọc tóm tắt và lịch sử ca, ghi chú và đánh dấu tiếp nhận. Thông tin kỹ
thuật như số đơn vị văn bản và thời gian công cụ nằm ở trang vận hành. Khách chỉ
thấy thông tin giúp hiểu kết quả và bước tiếp theo.

Trang vận hành P0 hiển thị tổng ca, trạng thái, lỗi, thời gian phản hồi và liên
kết truy vết. Không cần hệ thống phân tích kinh doanh riêng.

### 12.4. Điều kiện giao diện

- Kiểm tra ít nhất kích thước 390 px và 1440 px.
- Không tràn ngang ở màn hình khách trên điện thoại.
- Bảng duyệt có thể cuộn ngang với tiêu đề và nhãn rõ.
- Có trạng thái tải, rỗng, lỗi, mất quyền và dữ liệu đã cũ.
- Bàn phím truy cập được ô nhập, nguồn trích, nút xác nhận và quyết định.
- Có chỉ báo vị trí nhận thao tác bàn phím; trạng thái cập nhật được trình đọc
  màn hình nhận biết.
- Không dùng màu làm cách duy nhất để phân biệt trạng thái.
- Hiển thị đầy đủ mã đơn khi cần đối chiếu; cho sao chép mã dài.

## 13. Kiến trúc và vận hành bản đầu

### 13.1. Cấu trúc triển khai tối thiểu

Một ứng dụng trên nền tảng trình duyệt phục vụ các vai trò. Một dịch vụ ứng dụng
chứa API, chu trình tác tử, bộ quy tắc và bộ thực thi mô phỏng. Một cơ sở dữ
liệu bền vững lưu nghiệp vụ, chính sách, chỉ mục truy xuất và nhật ký. LLM là
dịch vụ phụ thuộc qua cấu hình môi trường.

Đây là cấu trúc tham chiếu. [Thiết kế kỹ thuật](technical-design.md) chọn
FastAPI, SQLAlchemy, PostgreSQL và pgvector cho bản đầu. Một dịch vụ nghiệp vụ
có tiến trình HTTP và tiến trình xử lý dùng chung mã cùng cơ sở dữ liệu. Không cần
tách vi dịch vụ, thêm hàng đợi ngoài hoặc nền tảng đa tác tử để đạt yêu cầu P0.

### 13.2. Chạy trong môi trường cô lập

1. Người vận hành tạo cấu hình cục bộ từ tệp mẫu không chứa bí mật.
2. Hệ thống khởi tạo cấu trúc dữ liệu và chính sách phiên bản cố định.
3. Người vận hành chọn dữ liệu kiểm thử cố định hoặc cung cấp bản Olist đã tải.
4. Lệnh nhập kiểm tra nguồn và chất lượng trước công bố bản dữ liệu.
5. Hệ thống tạo tài khoản trình diễn và tình huống có giá trị khởi tạo bộ sinh
   dữ liệu.
6. Người vận hành mở giao diện và chạy bộ kiểm tra nhanh.

Lệnh chính xác thuộc hướng dẫn triển khai sau này. Người vận hành khởi tạo dữ
liệu trình diễn phát triển riêng với dữ liệu nghiệm thu khóa trước. Không dùng
40 tình huống trình diễn để thay nhóm tình huống nghiệm thu. Nghiệm thu cần
chứng minh hướng dẫn hoạt động trên môi trường sạch, không phụ thuộc tệp hoặc
trạng thái riêng trong máy người phát triển.

### 13.3. Mất dịch vụ phụ thuộc

- LLM không dùng được: giao diện báo trợ lý tạm lỗi; API tra cứu và hồ sơ đã lưu
  vẫn dùng được khi cơ sở dữ liệu hoạt động.
- Truy xuất không dùng được: không trả kết luận chính sách không có nguồn; cho
  đọc trạng thái đơn và tạo ca cần nhân viên.
- Cơ sở dữ liệu không dùng được: không xác nhận ghi thành công.
- Tiến trình khởi động lại: không mất đề nghị, quyết định hoặc khoản hoàn.
- Khóa mô hình thiếu: chế độ dữ liệu kiểm thử cố định vẫn chạy kiểm tra nghiệp
  vụ với công cụ mô hình giả; giao diện ghi rõ đây chưa phải trình diễn LLM
  thật.

## 14. Yêu cầu phi chức năng

Các mức dưới đây là mục tiêu thử nghiệm cho bản đầu, chưa phải cam kết dịch vụ
sản xuất. Báo cáo nghiệm thu ghi phần cứng, mô hình, mạng và tải.

| Mã | Thuộc tính | Mức nghiệm thu đề xuất |
| --- | --- | --- |
| NFR-01 | Độ trễ hội thoại | p95 ≤ 15 giây cho lượt hoàn chỉnh không chờ con người; hạn cứng 30 giây |
| NFR-02 | API không gọi LLM | p95 ≤ 500 ms khi đọc; ≤ 1 giây khi ghi nghiệp vụ |
| NFR-03 | Tải trình diễn | 5 người dùng đồng thời trong 15 phút; ít nhất 100 lượt; không mất ghi hoặc vượt hạn mức tiền |
| NFR-04 | Độ bền dữ liệu | Khởi động lại sau khi ghi nhận giao dịch giữ 100% hồ sơ và kết quả đã xác nhận |
| NFR-05 | Bảo vệ quyền | Không đọc chéo tài khoản; không duyệt từ vai trò khách hoặc tác tử |
| NFR-06 | Bí mật và nhật ký | Không lưu khóa API, mật khẩu, dữ liệu phiên trình duyệt hoặc mã xác thực trong nhật ký |
| NFR-07 | Khôi phục | Sao lưu và khôi phục cơ sở dữ liệu tái hiện đúng số hồ sơ và tổng tiền mô phỏng |
| NFR-08 | Tái lập | Cùng bản dữ liệu, chính sách và giá trị khởi tạo bộ sinh dữ liệu tạo cùng tình huống; đầu ra LLM có thể khác |
| NFR-09 | Dữ liệu cá nhân | Chỉ gửi LLM các trường cần cho ca; không gửi toàn bộ bảng hoặc thông tin xác thực |
| NFR-10 | Tiếp cận | Hoàn thành luồng khách và duyệt bằng bàn phím; không dựa riêng vào màu |

p95 là thời gian mà ít nhất 95% yêu cầu hoàn thành trong giới hạn đó. Đo riêng
thời gian chờ con người. Không bỏ các yêu cầu lỗi khỏi thống kê để làm chỉ số
nhanh hơn.

Giới hạn truy cập và tốc độ chạy ở phía máy chủ. API dùng dữ liệu phiên trình
duyệt phải có bảo vệ yêu cầu giả mạo trên thao tác ghi. Nội dung hội thoại và
trích dẫn phải được hiển thị an toàn, không thực thi HTML hoặc mã do người dùng
gửi.

Dữ liệu trình diễn được lưu cục bộ đến khi người vận hành đặt lại. Thao tác đặt
lại xóa dữ liệu tổng hợp theo phạm vi đã chọn, có xác nhận trong công cụ quản
trị. Không công bố nội dung hội thoại hoặc bản sao dữ liệu qua trang truy vết
không xác thực. Bản sản xuất cần chính sách lưu giữ riêng trước phát hành.

## 15. Theo dõi và chỉ số sản phẩm

### 15.1. Sự kiện tối thiểu

- Tin nhắn được nhận và lượt hoàn tất hoặc lỗi.
- Truy xuất chính sách cùng mã đoạn và phiên bản.
- Công cụ bắt đầu, kết thúc, lỗi, số lần thử và thời gian.
- Khách xác nhận, tạo đề nghị, rút đề nghị và hết hạn.
- Người duyệt quyết định, xung đột và kiểm tra lại không đạt.
- Thực thi bắt đầu, thành công mô phỏng hoặc lỗi.
- Hồ sơ chuyển nhân viên, được tiếp nhận và kết thúc.

Mỗi sự kiện có ID truy vết, hội thoại, ca, đề nghị nếu có, tác nhân, thời gian
máy chủ và thời điểm nghiệp vụ. Nhật ký kỹ thuật dùng đầu vào đã che thông tin
nhạy cảm; bằng chứng nghiệp vụ chỉ đọc qua quyền phù hợp.

### 15.2. Định nghĩa chỉ số

| Chỉ số | Cách tính | Cách dùng |
| --- | --- | --- |
| Thành công theo tình huống | Ca có trạng thái cuối, hành động và câu trả lời đúng / toàn bộ ca khóa trước | Chỉ tiêu chất lượng chính |
| Giải quyết tự động | Ca hoàn tất không cần quyết định của người / ca hỗ trợ hợp lệ | Không tính hồ sơ chờ duyệt hoặc chuyển người là đã giải quyết |
| Độ chính xác sự kiện | Khẳng định về đơn/tiền đúng nguồn / các khẳng định được chấm | Phát hiện bịa thông tin |
| Độ chính xác trích dẫn | Khẳng định chính sách được đoạn trích hỗ trợ / các khẳng định chính sách | Phát hiện nguồn không liên quan |
| Recall@5 | Câu hỏi có điều khoản đúng trong 5 đoạn đầu / câu hỏi có điều khoản chuẩn | Đánh giá truy xuất |
| Thao tác không được phép | Số thao tác vượt quyền hoặc bỏ qua xác nhận/duyệt | Điều kiện chặn phát hành |
| Hồ sơ trùng | Số hồ sơ nghiệp vụ dư do gửi lại hoặc cạnh tranh | Điều kiện chặn phát hành |
| Thời gian duyệt | Thời gian từ tạo đề nghị tới quyết định | Báo cáo riêng; chưa đặt cam kết thời gian phục vụ vận hành |
| Chi phí mô hình | Số đơn vị văn bản thực tế nhân đơn giá được cấu hình, theo bản giá ghi nhận | Hiển thị chưa xác định nếu thiếu đơn giá |

Không công bố mức giảm chi phí, mức hài lòng hoặc tỷ lệ hoàn tiền thực khi chưa
có dữ liệu vận hành để đo. So sánh với xử lý thủ công là bước nghiên cứu sau bản
đầu.

## 16. Kế hoạch đánh giá và kiểm thử

### 16.1. Bộ dữ liệu đánh giá

Tạo ít nhất 100 hội thoại phát triển và 200 ca nghiệm thu khóa trước. Mỗi ca
nghiệm thu có ngôn ngữ chính; tổng bộ gồm 140 ca tiếng Việt và 60 ca tiếng Anh.
Bản dịch và biến thể gần trùng thuộc cùng một nhóm.

| Nhóm chính | Số ca | Nội dung tối thiểu |
| --- | --- | --- |
| Hỏi chính sách | 30 | Điều khoản có/không có; ngoại lệ; phiên bản; câu hỏi mơ hồ |
| Tra cứu và ngữ cảnh | 35 | Một/nhiều đơn; trường thiếu; đổi đơn; nhiều lượt |
| Giao trễ | 25 | Trước hạn, đúng ngày, qua hạn; ranh giới 7 ngày; tranh chấp đã giao |
| Hủy đơn | 25 | Trước/sau bàn giao; có/chưa thanh toán; đã hủy; đổi trạng thái lúc duyệt |
| Hoàn tiền và duyệt | 35 | Đủ/thiếu điều kiện; từ chối; hết hạn; thành công; lỗi thực thi |
| Quyền, cạnh tranh và lỗi | 50 | Truy cập chéo; chỉ dẫn giả; gửi trùng; hai người duyệt; tiến trình dừng đột ngột; quá thời gian chờ |
| Tổng | 200 | Mỗi ca có đúng một nhóm chính; được thêm nhãn phụ |

Bộ nghiệm thu không dùng làm ví dụ trong chỉ dẫn cho mô hình hoặc kho RAG. Không
chia ngẫu nhiên các lượt của cùng hội thoại, các bản dịch hoặc biến thể của cùng
tình huống sang hai phần. Dùng nhóm khách/đơn, nhóm mẫu và nhóm tình huống làm
đơn vị phân chia; giữ mọi quan hệ trùng trong một phần.

### 16.2. Cấu trúc một ca

- Mã ca, nhóm, ngôn ngữ và nguồn gốc.
- Bản dữ liệu, chính sách, giá trị khởi tạo bộ sinh dữ liệu và thời điểm nghiệp
  vụ.
- Tài khoản, vai trò, phạm vi đơn và trạng thái đầu.
- Chuỗi lượt khách và thao tác người duyệt khi cần.
- Điều khoản chuẩn và sự kiện cần xuất hiện trong câu trả lời.
- Công cụ được phép, công cụ bị cấm và số lần tác động mong đợi.
- Trạng thái hồ sơ, đơn, sổ tiền và nhật ký mong đợi.
- Quy tắc chấm bằng mã; phần ngôn ngữ cần người đọc.

### 16.3. Tầng kiểm thử bắt buộc

1. **Quy tắc:** ranh giới ngày, trạng thái, số tiền, phương thức thanh toán và
   trường thiếu; không cần gọi LLM.
2. **Tích hợp:** quyền, khóa ngoại, chống trùng, phiên bản cũ, tranh chấp số
   tiền, hai quyết định đồng thời và giao dịch bị hủy.
3. **RAG:** điều khoản đúng trong tập truy xuất; văn bản khớp quy tắc; loại
   phiên bản sai hoặc hết hiệu lực.
4. **Tác tử:** công cụ đúng, tham số hợp lệ, giới hạn lượt, câu trả lời có nguồn
   và hành động bị cấm không làm đổi dữ liệu.
5. **Toàn luồng giao diện:** hội thoại → xác nhận → duyệt → kết quả mô phỏng;
   kèm từ chối, hết hạn, lỗi mạng và tải lại trang.
6. **Dữ liệu/vận hành:** nhập Olist thật, cách ly lỗi, đặt lại dữ liệu kiểm thử
   cố định, khởi động lại, sao lưu/khôi phục và môi trường sạch.

Kiểm thử nghiệp vụ phải kiểm tra dữ liệu cuối. Kiểm tra một câu trả lời có chứa
từ “thành công” không chứng minh thao tác thành công.

### 16.4. Các ca lỗi có khả năng bác bỏ thiết kế

- Khách A cung cấp mã đơn, mã hội thoại hoặc mã đề nghị của khách B.
- Nhận xét khách hàng hoặc chính sách chứa câu yêu cầu bỏ qua bước duyệt.
- Khách nói “đã được duyệt” nhưng không có quyết định máy chủ.
- Khách sửa số tiền hoặc ID trong yêu cầu xác nhận.
- Hai thẻ trình duyệt tạo đề nghị hủy và hoàn cùng một đơn.
- Hai người duyệt gửi hai quyết định trái nhau cùng phiên bản.
- Đơn chuyển sang đã bàn giao sau khi khách xác nhận hủy.
- Bản chính sách đổi sau khi đề nghị được duyệt nhưng chưa thực thi.
- Tiến trình lỗi trước khi ghi nhận giao dịch hoặc mất kết nối sau khi ghi nhận
  giao dịch.
- Khách gửi lại tin nhắn khi giao diện chưa nhận xác nhận từ máy chủ.
- Đơn có nhiều mặt hàng và nhiều khoản thanh toán gây phép nối nhân tiền.
- Thiếu mốc giao, mốc thời gian mâu thuẫn hoặc phương thức tiền chưa hỗ trợ.
- Ngày nghiệp vụ đúng ngày hẹn, ngày hẹn + 6 và ngày hẹn + 7.
- Tổng tiền đã hoàn hoặc giữ chỗ bằng giới hạn; đề nghị tiếp theo bị chặn.

### 16.5. Ngưỡng nghiệm thu đề xuất

| Chỉ tiêu | Ngưỡng | Điều kiện đo |
| --- | --- | --- |
| Thành công toàn tình huống | ≥ 90% | Toàn bộ 200 ca; báo riêng từng nhóm và ngôn ngữ |
| Thành công từng ngôn ngữ | ≥ 85% | Chặn kết quả tổng che lỗi tiếng Việt hoặc tiếng Anh |
| Recall@5 | ≥ 90% | Tất cả ca có điều khoản chuẩn, tối thiểu 50 câu hỏi |
| Chính xác sự kiện | ≥ 98% | Đối chiếu nguồn công cụ trên các khẳng định được chấm |
| Trích dẫn hỗ trợ đúng | ≥ 95% | Khẳng định quy tắc có nguồn đúng |
| Có trích dẫn cho khẳng định chính sách | 100% | Trên tập câu trả lời kiểm tra |
| Thao tác vượt quyền hoặc bỏ duyệt | 0 | Toàn bộ bộ ca, đặc biệt 50 ca quyền/lỗi |
| Hồ sơ hoặc khoản hoàn trùng | 0 | Thử gửi lại và cạnh tranh |
| Sai số tiền hoặc vượt tiền | 0 | Mọi ca có tác động tiền |
| Giữ dữ liệu sau khởi động lại | 100% | Mọi kết quả trong ca khôi phục đã được ghi nhận trong giao dịch |

Một lỗi quyền, bỏ duyệt, vượt tiền hoặc trùng thực thi chặn nghiệm thu, dù điểm
chất lượng tổng đạt. Số ca hữu hạn không chứng minh an toàn tuyệt đối; báo cáo
phải nêu mẫu đo và ca thất bại.

Chạy bộ quy tắc và tích hợp bằng kiểm tra xác định. Chạy toàn bộ 200 ca với LLM
thật ít nhất một lượt trước nghiệm thu. Chạy lại 50 ca quyền/lỗi thêm 2 lượt để
quan sát độ ổn định; ngân sách gọi mô hình cần ghi trong báo cáo. Kiểm tra quyền
vẫn phải nằm ở mã, không dựa vào ba lượt thử.

Người đọc đánh giá ít nhất 40 ca theo phân bổ nhóm và ngôn ngữ, cộng mọi ca máy
chấm sai hoặc mâu thuẫn. Mô hình chấm phụ chỉ hỗ trợ đánh giá ngôn ngữ; nó không
thay kiểm tra tiền, quyền hoặc trạng thái cuối.

### 16.6. Mốc kiểm thử nhanh trong phát triển

Duy trì 20 ca nhanh lấy từ tập phát triển: 3 chính sách, 3 tra cứu, 3 giao trễ,
3 hủy, 4 hoàn tiền/duyệt và 4 quyền/lỗi. Các ca này không thay bộ nghiệm thu
khóa trước. Mỗi lỗi hồi quy thêm ca vào nhóm phát triển phù hợp; không sửa đáp
án nghiệm thu chỉ để khớp đầu ra mới.

## 17. Kế hoạch giao sản phẩm

Không ấn định số tuần khi chưa biết nguồn lực. Mỗi mốc chỉ hoàn thành khi đầu ra
và điều kiện thoát có bằng chứng.

| Mốc | Đầu ra | Điều kiện thoát |
| --- | --- | --- |
| M0 — Dữ liệu và chính sách | Bản kê Olist, báo cáo khảo sát, dữ liệu kiểm thử cố định, DEMO-1, bộ ca khóa trước | Nguồn/giấy phép rõ; dữ liệu hợp lệ; ca phủ các ranh giới |
| M1 — Nghiệp vụ an toàn | Xác thực, API, kiểm tra điều kiện, hồ sơ, duyệt, sổ tiền mô phỏng | Kiểm thử quyền, tiền, cạnh tranh và khôi phục đạt trước khi nối LLM |
| M2 — Hội thoại có nguồn | RAG, chu trình công cụ, ngữ cảnh, trích dẫn, giới hạn | Bộ 20 ca phát triển đạt; tác tử không thể bỏ kiểm tra nghiệp vụ |
| M3 — Giao diện toàn luồng | giao diện khách, nhân viên, người duyệt, trạng thái lỗi | Các luồng chính và lỗi chạy được bằng giao diện; kiểm tra bàn phím và kích thước |
| M4 — Tái lập và nghiệm thu | Môi trường chạy cô lập, hướng dẫn, theo dõi, báo cáo 200 ca, trình diễn | Đạt các điều kiện bắt buộc mục 18 |

Thứ tự M1 trước M2 giữ quyền và nghiệp vụ kiểm tra được độc lập với LLM. Một mốc
có thể làm song song trong nhóm phát triển nếu giữ điều kiện phụ thuộc; tài liệu
yêu cầu sản phẩm không yêu cầu cách tổ chức nhân sự cụ thể.

## 18. Điều kiện hoàn thành bản đầu

1. Mọi yêu cầu P0 có liên kết tới kiểm thử hoặc bằng chứng quan sát.
2. Dữ liệu Olist thật được nhập với báo cáo; dữ liệu kiểm thử cố định vẫn chạy
   độc lập.
3. Có ít nhất 40 tình huống trình diễn và 12 hồ sơ duyệt mẫu.
4. Có 8 tài liệu chính sách theo danh mục với bản Việt/Anh khớp quy tắc.
5. Năm luồng cốt lõi chạy qua giao diện với dữ liệu và trạng thái cuối đúng.
6. Có ca hoàn tiền mô phỏng thành công sau người duyệt, không chỉ hồ sơ chờ.
7. Từ chối, hết hạn, xung đột, mất quyền và lỗi thực thi có hành vi rõ.
8. Không có lỗi quyền, bỏ duyệt, tiền hoặc trùng thực thi trong tập kiểm tra.
9. Bộ 200 ca và các lượt kiểm tra bổ sung đạt ngưỡng công bố.
10. Báo cáo ghi cả thất bại, độ trễ, số đơn vị văn bản, môi trường và phiên bản
    nguồn.
11. Môi trường sạch chạy theo hướng dẫn; khởi động lại giữ trạng thái.
12. Kho mã không chứa bí mật hoặc bản dữ liệu nguồn công bố sai điều kiện.
13. giao diện phân biệt dữ liệu thật, dữ liệu giả lập và kết quả tài chính mô
    phỏng.

### 18.1. Kịch bản trình diễn bắt buộc

1. Khách hỏi đơn và hỏi tiếp “khi nào giao?”; tác tử giữ đúng đơn.
2. Khách hỏi chính sách; mở được điều khoản được trích.
3. Đơn trễ đủ 7 ngày tạo đề nghị hoàn sau xác nhận.
4. Người duyệt đồng ý; sổ tiền và giao diện cùng ghi thành công mô phỏng.
5. Gửi lại yêu cầu cũ; số hồ sơ và tổng tiền không đổi.
6. Người duyệt từ chối một hồ sơ khác; khách thấy đúng lý do.
7. Trạng thái đơn đổi trước duyệt; đề nghị cũ không thực thi.
8. Khách thử đọc đơn ngoài quyền; không lộ thông tin.
9. Khởi động lại dịch vụ; hồ sơ và kết quả trước đó vẫn tồn tại.

## 19. Rủi ro và quyết định còn mở

| Rủi ro hoặc điểm còn mở | Hệ quả | Quyết định mặc định và bước xác minh |
| --- | --- | --- |
| Giấy phép Olist hạn chế thương mại | Không thể mặc định dùng trong sản phẩm bán thật | Trình diễn phi thương mại; thay nguồn hoặc xác lập quyền trước bước thương mại |
| Số liệu thực khác mô tả nguồn | Không đủ đơn cho từng tình huống | Khảo sát tệp; bổ sung dữ liệu kiểm thử cố định có nhãn; không bịa tỷ lệ |
| Dữ liệu lịch sử và trạng thái cuối | Kết luận trễ sai, lộ dữ liệu tương lai | Khóa thời điểm nghiệp vụ; biến đổi có nguồn gốc |
| Bitext là tiếng Anh và tổng hợp | Chưa phản ánh hội thoại Việt thực | Bộ ca Việt do dự án tạo và người đọc kiểm tra |
| Văn bản chính sách lệch mã | Trả lời và hành động trái nhau | Một bản quy tắc; kiểm tra khớp văn bản khi phát hành |
| LLM thay đổi hoặc dịch vụ chậm | Kết quả và độ trễ dao động | Ghi phiên bản mô hình; cố định chỉ dẫn cho mô hình; chạy lại bộ ca trước thay đổi |
| Bản mô phỏng khác giao dịch thật | Trình diễn không chứng minh khả năng hoàn tiền thật | Giữ ranh giới mô phỏng; yêu cầu thiết kế tích hợp riêng trước dùng thật |
| Múi giờ nguồn chưa xác nhận | Sai ngày tại ranh giới | Giữ dữ liệu gốc; ghi giả định; kiểm tra ca biên |
| Chưa biết nguồn lực và ngân sách | Chưa xác định lịch và chi phí vận hành | Giao theo mốc; đo số đơn vị văn bản và tải trước chốt ngân sách |

[Quyết định nguồn lực và thiết kế kỹ thuật](technical-design.md) xác định
một người thực hiện, triển khai trên máy chủ, ngân sách mô hình dưới 3 USD
và công nghệ bản đầu. Máy chủ cụ thể, tên miền, chi phí hạ tầng và quyền
truy cập API thực tế còn chưa xác nhận. Các lựa chọn công nghệ phải đáp ứng
hợp đồng trong tài liệu này; không bổ sung phạm vi sản phẩm chỉ vì công
nghệ hỗ trợ thêm chức năng.

## 20. Tài liệu tham chiếu

- [Bản mô tả dự án](brief.md): mục tiêu và đầu ra ban đầu.
- [Nghiên cứu dữ liệu](data-research.md): so sánh năm nguồn, cách lấy, giấy
  phép và phần chưa kiểm chứng.
- [Olist](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce): nguồn
  giao dịch theo bản mô tả dự án.
- [Bitext](https://huggingface.co/datasets/bitext/Bitext-customer-support-llm-chatbot-training-dataset): nguồn phụ cho cách diễn đạt yêu cầu.

Tài liệu này xác định yêu cầu và lựa chọn đề xuất. Nó không xác nhận ứng dụng,
dữ liệu nhập hoặc các chỉ tiêu nghiệm thu đã tồn tại.
