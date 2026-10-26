# Nguồn lực và thiết kế kỹ thuật Order Care

Ngày quyết định: 25/10/2026. Phạm vi: S-04 và S-05 trong
[danh sách kiểm tra](checklist.md). Yêu cầu nghiệp vụ theo
[tài liệu yêu cầu sản phẩm](prd.md).

Tài liệu này ghi quyết định để bắt đầu triển khai. M1-01–M1-04 có cấu trúc
dữ liệu, xác thực, API hội thoại và tra cứu đơn qua kiểm thử PostgreSQL
ngày 26/10/2026.
Tiến độ và bằng chứng nằm trong danh sách kiểm tra. Chưa có kết quả thử
mô hình, đo tải hoặc triển khai máy chủ để xác nhận toàn bộ thiết kế.

## 1. Nguồn lực và nơi chạy

| Nội dung | Quyết định | Cơ sở |
| --- | --- | --- |
| Nhân lực | Một người thực hiện và vận hành | Người dùng xác nhận |
| Nơi chạy | Triển khai trên một máy chủ | Người dùng xác nhận |
| Mô hình ưu tiên | Gemma miễn phí qua API của Google AI Studio | Người dùng yêu cầu |
| Phương án mô hình thay thế | OpenAI, trong cùng giới hạn chi phí | Người dùng cho phép |
| Ngân sách mô hình | Tổng chi phí thử nghiệm dưới 3 USD | Người dùng xác nhận |
| Máy chủ đề xuất | Linux, 2 vCPU, RAM 4 GB, SSD 20 GB; chạy Docker Compose | Giả định kỹ thuật ban đầu, cần đo lại |
| Lịch thực hiện | Theo M0 đến M4; chưa ấn định ngày hoàn thành | Chưa có thời lượng làm việc mỗi tuần |

Ngân sách dưới 3 USD áp dụng cho mô hình theo câu trả lời của người dùng.
Chi phí thuê máy chủ, tên miền và lưu bản sao chưa được xác định.
Thiết kế dùng API mô hình từ xa nên máy chủ ứng dụng không cần GPU.
Google AI Studio cung cấp quyền truy cập mô hình; ứng dụng Order Care
chạy trên máy chủ riêng.

Những thông tin còn thiếu trước triển khai gồm máy chủ cụ thể, tên miền,
quyền truy cập API và hạn mức của tài khoản. Chưa có bằng chứng tài khoản
có thể gọi mô hình hoặc máy chủ đề xuất đạt tải nghiệm thu.

## 2. Công nghệ được chọn

| Phần | Lựa chọn | Lý do |
| --- | --- | --- |
| Ngôn ngữ máy chủ | Python 3.11 | Một ngôn ngữ cho dữ liệu, nghiệp vụ và tác tử |
| Cài thư viện | uv đọc `requirements.txt` | Người dùng chọn uv; dùng môi trường `.venv` của dự án |
| Nền tảng ứng dụng | FastAPI và Pydantic 2 | Người dùng chọn FastAPI; kiểm tra dữ liệu và mô tả API từ lược đồ có kiểu |
| Giao diện | Mẫu trang Jinja2, CSS và JavaScript chuẩn; FastAPI phục vụ cùng nguồn | Phục vụ khách, nhân viên và người duyệt từ cùng ứng dụng |
| Cơ sở dữ liệu | PostgreSQL 17, SQLAlchemy 2 và trình kết nối Psycopg 3 | Lưu nghiệp vụ bền vững; dùng ràng buộc, giao dịch và khóa dòng |
| Thay đổi cấu trúc dữ liệu | Alembic | Quản lý phiên bản cấu trúc và khởi tạo cơ sở dữ liệu từ sạch |
| Tài khoản và phiên | Mật khẩu dùng Argon2 qua `pwdlib[argon2]`; phiên lưu trong PostgreSQL | Máy chủ kiểm soát thời hạn, thu hồi phiên, vai trò và chủ sở hữu dữ liệu |
| Truy xuất chính sách | pgvector trong PostgreSQL; gói Python `pgvector` | Giữ chính sách, véc-tơ và dữ liệu nghiệp vụ trong cùng cơ sở dữ liệu |
| Mô hình hội thoại | `gemma-4-26b-a4b-it`, gói `google-genai` | Ưu tiên Gemma miễn phí với lời gọi công cụ có cấu trúc |
| Mô hình tạo véc-tơ | `gemini-embedding-2`, 768 chiều, gói miễn phí | Cùng nhà cung cấp với mô hình chính; lưu trực tiếp trong pgvector |
| Mô hình thay thế | `gpt-6-luna`, Responses API, gói `openai` | Có lời gọi công cụ và đầu ra có cấu trúc; chỉ dùng khi được cấu hình |
| Kiểm thử | pytest, AnyIO, HTTPX và Playwright Python | Kiểm tra nghiệp vụ, giao dịch, API và toàn luồng giao diện |
| Đóng gói và phục vụ | Docker Compose; Uvicorn phục vụ FastAPI | Chạy trên một máy chủ với cùng bản ứng dụng |

FastAPI dùng Pydantic để kiểm tra dữ liệu và tạo mô tả API theo OpenAPI.
[Tính năng FastAPI](https://fastapi.tiangolo.com/features/).
Jinja2 có tích hợp mẫu trang qua FastAPI.
[Mẫu trang](https://fastapi.tiangolo.com/advanced/templates/).
Alembic quản lý thay đổi cấu trúc dữ liệu cho SQLAlchemy.
[Tài liệu Alembic](https://alembic.sqlalchemy.org/en/latest/).
PostgreSQL 17 còn được hỗ trợ tới tháng 11/2029.
[Nguồn PostgreSQL](https://www.postgresql.org/support/versioning/).

Google công bố hai mẫu Gemma 4 trên API và AI Studio.
[Thông báo phát hành](https://ai.google.dev/gemini-api/docs/changelog).
Gemma 4 hỗ trợ lời gọi công cụ và chỉ dẫn hệ thống theo tích hợp chính
thức của Google. Chọn gói `google-genai` để gọi API trực tiếp.
[Mã tích hợp của Google](https://github.com/google/adk-python/blob/main/src/google/adk/models/gemma_llm.py).

Google hỗ trợ véc-tơ 768 chiều cho `gemini-embedding-2`.
[Tài liệu véc-tơ](https://ai.google.dev/gemini-api/docs/embeddings).
pgvector có tích hợp SQLAlchemy và phép tìm láng giềng chính xác.
[Tích hợp Python](https://github.com/pgvector/pgvector-python),
[cơ chế truy xuất](https://github.com/pgvector/pgvector).

Khi tạo môi trường, dùng bản vá được hỗ trợ trong các dòng đã chọn.
Khóa phiên bản phụ thuộc và bản ảnh Docker trong bản triển khai.
Chưa có tệp khóa hoặc bản dựng để xác nhận tương thích thực tế.

## 3. Mô hình và giới hạn chi phí

### 3.1. Cấu hình mặc định

Ứng dụng gọi Gemma 4 qua API gốc của Google bằng `google-genai`.
Ứng dụng tự giữ hội thoại trong PostgreSQL. Nó chỉ gửi ngữ cảnh cần cho
lượt hiện tại và bảy công cụ thuộc danh sách trong tài liệu yêu cầu.

Gemma 4 và đầu vào văn bản của Gemini Embedding 2 có gói miễn phí theo
bảng giá tại ngày tra cứu. Nội dung ở gói miễn phí có thể được dùng để
cải thiện sản phẩm của Google. Chỉ gửi chính sách của dự án và dữ liệu
trình diễn đã ẩn danh; không gửi bí mật hoặc toàn bộ bảng nguồn.
[Bảng giá Google](https://ai.google.dev/gemini-api/docs/pricing).

Hạn mức phụ thuộc tài khoản và không bảo đảm công suất thực tế. Lưu hạn
mức đang có khi cấu hình. Khi nhận lỗi giới hạn, dừng hoặc thử lại theo
giới hạn của lượt; không tự chuyển sang nhà cung cấp trả phí.
[Hạn mức Google](https://ai.google.dev/gemini-api/docs/rate-limits).

Không tự đổi Gemma 4 sang Gemma 3. Hai dòng có hợp đồng gọi công cụ khác
nhau theo tích hợp của Google. Quyền truy cập, khả năng gọi đủ bảy công
cụ và chất lượng Việt/Anh phải qua bộ 20 ca trước khi nghiệm thu M2.

### 3.2. Phương án OpenAI

Người vận hành có thể chọn `gpt-6-luna` qua Responses API. Đặt mức suy
luận `none` để ưu tiên giới hạn thời gian và chi phí. Vẫn kiểm tra hành
vi bằng cùng bộ ca; lựa chọn này chưa chứng minh chất lượng đạt yêu cầu.
Mô hình hỗ trợ lời gọi công cụ và đầu ra có cấu trúc. Giá tiêu chuẩn
được công bố là 0,10 USD cho một triệu đơn vị văn bản vào và 0,50 USD cho
một triệu đơn vị văn bản ra.
[Tài liệu OpenAI](https://developers.openai.com/api/docs/models/gpt-6-luna).

Phương án này dùng số dư hoặc điều kiện thanh toán của tài khoản sẵn có.
Chưa xác nhận tài khoản có quyền truy cập hay số dư. Không nạp tiền hoặc
đăng ký thanh toán khi khoản phải trả vượt ngân sách người dùng.

### 3.3. Cách giữ ngân sách

1. Đặt giới hạn chi phí sử dụng mô hình của dự án là 2,50 USD cho đợt
   thử nghiệm đầu. Phần còn lại dưới 3 USD dành cho chênh lệch đối soát.
2. Ghi chi phí đã dùng và khoản dự trù của lời gọi chưa xong trong cơ sở
   dữ liệu. Kiểm tra tổng trong giao dịch trước mỗi lời gọi trả phí để
   các phiên đồng thời không vượt giới hạn.
3. Dự trù theo số đơn vị văn bản đầu vào, giới hạn đầu ra và giá của mô
   hình đã chọn. Không gọi trả phí khi thiếu thông tin giá hoặc không
   thể xác định mức chi phí tối đa.
4. Đối soát theo số liệu sử dụng API. Lời gọi quá thời gian mà chưa rõ
   chi phí vẫn giữ khoản dự trù; không mặc định chi phí bằng không.
5. Tính cả lời gọi thử lại và mọi lời gọi có phí để tạo véc-tơ. Không
   bật công cụ tính phí ngoài bảy công cụ của dự án. Không tự nạp tiền.

Ví dụ dự toán với OpenAI: một lượt dùng đủ 12.000 đơn vị văn bản vào và
2.000 đơn vị văn bản ra có giá 0,0022 USD theo giá trên. Với 300 lượt,
chi phí là 0,66 USD. Đây là phép tính dự toán, chưa phải số đo.

Bộ nghiệm thu gồm 200 ca và hai lượt lặp lại của 50 ca quyền/lỗi, tức
300 lần chạy ca. Một ca có thể có nhiều lượt hội thoại; 300 lần chạy ca
không đồng nghĩa 300 lượt mô hình. Đo trên bộ phát triển trước khi chạy
nghiệm thu. Hết ngân sách thì báo phần chưa chạy; không giảm bộ ca hoặc
hạ tiêu chí nghiệm thu để khớp ngân sách.

Giới hạn ứng dụng chỉ kiểm soát lời gọi qua Order Care. Dùng dự án hoặc
khóa API riêng để đối soát. Khoản nạp, thuế và chi phí ngoài ứng dụng
chưa được xác nhận; không coi dự toán là cam kết hóa đơn dưới 3 USD.

## 4. Cấu trúc ứng dụng

Một dịch vụ nghiệp vụ dùng một kho mã và một bản ảnh ứng dụng. Dịch vụ
có tiến trình phục vụ HTTP và tiến trình xử lý đề nghị đã duyệt. Hai
tiến trình gọi cùng mã nghiệp vụ và dùng PostgreSQL để lưu trạng thái.
Tiến trình xử lý không cung cấp API riêng cho khách hoặc mô hình.

| Phần trong ứng dụng | Trách nhiệm |
| --- | --- |
| Tài khoản và quyền | Tài khoản, phiên trong PostgreSQL, vai trò và ánh xạ khách hàng; kiểm tra quyền từng tài nguyên |
| Dữ liệu đơn | Nhập Olist, cách ly dòng lỗi, dữ liệu gốc chỉ đọc và thay đổi trình diễn riêng |
| Nghiệp vụ | Quy tắc DEMO-1, tiền, xác nhận, ca hỗ trợ, duyệt và thực thi mô phỏng |
| Chính sách | Phiên bản quy tắc, điều khoản Việt/Anh, véc-tơ và nguồn trích |
| Hội thoại | Lịch sử, chọn đơn, chu trình công cụ và giới hạn lượt |
| Vận hành | Nhật ký kiểm toán, truy vết, chi phí, bộ ca và lệnh quản trị |

Các phần trên là phạm vi trách nhiệm trong cùng ứng dụng. Chỉ tạo
mô-đun khi triển khai phần tương ứng. FastAPI nhận yêu cầu và kiểm tra
lược đồ bằng Pydantic. Quyền, chủ sở hữu và điều kiện nghiệp vụ vẫn
được kiểm tra trong các hàm nghiệp vụ.

Mật khẩu được băm và xác minh bằng `pwdlib[argon2]`. Máy chủ tạo mã
phiên ngẫu nhiên bằng thư viện chuẩn `secrets`; chỉ lưu mã băm của mã
phiên trong PostgreSQL cùng tài khoản, thời hạn và trạng thái thu hồi.
Trình duyệt nhận mã phiên qua cookie, tức dữ liệu phiên của trình
duyệt, với `HttpOnly`, `Secure`, `SameSite=Lax`. Máy chủ đọc lại phiên
và quyền trên mỗi yêu cầu.
[Băm mật khẩu](https://fastapi.tiangolo.com/tutorial/security/oauth2-jwt/).

Mọi yêu cầu ghi từ trình duyệt phải qua kiểm tra chống giả mạo bằng mã
gắn với phiên; áp dụng cả đăng nhập và đăng xuất. Cấp lại mã phiên sau
đăng nhập; đăng xuất thu hồi phiên ở máy chủ. Giới hạn tốc độ phía máy
chủ cho đăng nhập và API. Không đưa mật khẩu, mã phiên hoặc đầu vào
nhạy cảm vào phản hồi lỗi và nhật ký.

Giao diện dùng Jinja2 cho trang khách, nhân viên và người duyệt.
JavaScript gọi API cùng nguồn để gửi tin, xác nhận và cập nhật trạng
thái. Mọi trạng thái nghiệp vụ lấy từ kết quả có cấu trúc của máy chủ.

API và giao diện cùng gọi hàm nghiệp vụ. Mô hình chỉ nhận bảy công cụ
ở mục 10.1 của tài liệu yêu cầu. Xác nhận của khách đi trực tiếp từ giao
diện tới máy chủ. Chức năng duyệt và thực thi nằm ngoài công cụ mô hình.

Các luồng gọi mô hình dùng API bất đồng bộ của SDK. Truy cập dữ liệu
dùng `AsyncSession` của SQLAlchemy với Psycopg 3. Mỗi thao tác nghiệp
vụ dùng phiên truy cập riêng; không chia sẻ phiên giữa các tác vụ đồng
thời. Pydantic mô tả đầu vào API và công cụ; máy chủ từ chối trường
ngoài lược đồ tại các thao tác nhạy cảm.
[Phiên bất đồng bộ](https://docs.sqlalchemy.org/en/20/orm/extensions/asyncio.html).

## 5. Giao dịch và khôi phục

Dùng `AsyncSession.begin()` cho thay đổi nghiệp vụ cùng nhật ký.
Khóa dòng đơn bằng `select(...).with_for_update()` trước khi tạo đề
nghị nhạy cảm, duyệt hoặc giữ quyền thực thi. Mọi luồng dùng cùng thứ
tự khóa: đơn, đề nghị, kết quả thực thi. Đọc lại phiên bản và hiện trạng
trong giao dịch sau khi giữ khóa. API hội thoại M1-03 mở giao dịch qua
`transaction_scope()`. Hàm dịch vụ nhận `AsyncSession` và chỉ `flush`;
API chỉ trả thành công sau khi giao dịch được ghi nhận. Các thao tác hủy,
duyệt và thực thi ở mốc sau phải giữ ranh giới giao dịch tương ứng.
[Giao dịch SQLAlchemy](https://docs.sqlalchemy.org/en/20/orm/extensions/asyncio.html),
[khóa dòng](https://docs.sqlalchemy.org/en/20/core/selectable.html#sqlalchemy.sql.expression.GenerativeSelect.with_for_update).

Gửi tin khóa tài khoản trước hội thoại vì khóa chống trùng có phạm vi
tài khoản. Hai yêu cầu cùng khách được xử lý lần lượt trong giao dịch;
khóa giữ tới commit. Ràng buộc duy nhất trên hội thoại và số thứ tự ngăn
tin trùng thứ tự. Khi gửi lại, dịch vụ đối chiếu hội thoại, người gửi,
vai trò và nội dung trước khi trả tin đã lưu.

Cơ sở dữ liệu giữ ràng buộc duy nhất cho khóa chống trùng, quyết định
theo phiên bản và kết quả thực thi. Khóa dòng đơn cùng ràng buộc duy
nhất bảo vệ một đề nghị nhạy cảm hoạt động và trần tiền chung của hủy
với hoàn tiền. Tiền lưu bằng số nguyên centavo.

Tiến trình xử lý đọc đề nghị đã duyệt từ cơ sở dữ liệu. Nó giữ quyền
thực thi có hạn và đọc lại điều kiện trước tác động. Cập nhật đơn, sổ
tiền, kết quả và nhật ký trong một giao dịch. Khi khởi động lại, nó đối
soát kết quả đã lưu trước khi nhận lại quyền hết hạn. Thử lại tự động
tối đa hai lần theo tài liệu yêu cầu.

Không giữ giao dịch cơ sở dữ liệu trong lúc chờ mô hình hoặc người
duyệt. Các lời gọi mô hình không được tự động thực thi hàm Python;
máy chủ kiểm tra tên công cụ, đầu vào và quyền trước mỗi tác động.

## 6. Truy xuất và kiểm thử

Mỗi đoạn chính sách giữ đủ điều kiện, ngoại lệ, phiên bản và điều khoản.
Tạo véc-tơ riêng cho từng đoạn bằng `gemini-embedding-2`, 768 chiều.
Không gộp nhiều đoạn thành một véc-tơ. Cố định định dạng văn bản truy
vấn và tài liệu theo hướng dẫn của mô hình.
[Hướng dẫn tạo véc-tơ](https://ai.google.dev/gemini-api/docs/embeddings).

Lọc cửa hàng, thời điểm nghiệp vụ và phiên bản trước khi tìm tối đa năm
đoạn bằng khoảng cách cosine trong pgvector. Dùng phép tìm chính xác
cho kho tám tài liệu ban đầu. Ngưỡng nhận kết quả được chọn bằng bộ phát
triển; không suy ngưỡng từ bộ nghiệm thu. Đổi mô hình hoặc số chiều phải
tạo lại véc-tơ trong một bản chỉ mục riêng.

| Phạm vi kiểm tra | Công cụ và bằng chứng |
| --- | --- |
| Quy tắc, tiền và thời gian | pytest; kiểm tra ranh giới và trạng thái cuối |
| Quyền, cạnh tranh và giao dịch | pytest với AnyIO và PostgreSQL thật; kết nối cùng phiên SQLAlchemy riêng cho từng tác nhân đồng thời |
| API | HTTPX với ứng dụng FastAPI; kiểm tra lược đồ, quyền, lỗi, xác nhận và chống trùng |
| Truy xuất | Bộ câu hỏi có điều khoản chuẩn; đo Recall@5 và loại phiên bản sai |
| Điều phối mô hình | Mô hình giả cho lỗi, giới hạn và thứ tự công cụ; mô hình thật cho bộ 20 ca và nghiệm thu |
| Giao diện | Playwright Python trên ứng dụng FastAPI do Uvicorn phục vụ; luồng khách và duyệt, bàn phím, 390 px và 1440 px |
| Vận hành | Thử dừng tiến trình, mất phản hồi sau giao dịch, sao lưu và khôi phục |

Kiểm thử bất đồng bộ dùng pytest, AnyIO và HTTPX.
[Kiểm thử FastAPI](https://fastapi.tiangolo.com/advanced/async-tests/).
Kiểm thử cạnh tranh và khôi phục dùng giao dịch thực trên PostgreSQL,
không bọc cả ca trong một giao dịch chung che khuất tác động đã ghi.
Kiểm thử môi trường sạch chạy Alembic trước khi tạo dữ liệu mẫu.
Playwright hỗ trợ tự động hóa trình duyệt bằng Python.
[Tài liệu Playwright](https://playwright.dev/python/docs/intro).

## 7. Triển khai và bước xác minh

Docker Compose chạy ứng dụng và PostgreSQL trên một máy chủ. Tiến trình
HTTP và tiến trình xử lý dùng cùng bản ảnh ứng dụng. Cơ sở dữ liệu dùng
vùng lưu bền vững. Cấu hình nguồn Olist dưới dạng chỉ đọc; không đưa
dữ liệu gốc hoặc bí mật vào bản ảnh.
[Triển khai Compose](https://docs.docker.com/compose/how-tos/production/).

Uvicorn phục vụ FastAPI. Tiến trình xử lý đề nghị chạy bằng lệnh riêng
từ cùng mã ứng dụng. Trạng thái công việc nằm trong PostgreSQL để tiếp
tục sau khi tiến trình dừng. Alembic cập nhật cấu trúc một lần trước
khi khởi động các tiến trình ứng dụng.
[Phục vụ FastAPI](https://fastapi.tiangolo.com/deployment/manually/),
[đóng gói Docker](https://fastapi.tiangolo.com/deployment/docker/).

Máy chủ phục vụ qua HTTPS, dùng bộ chuyển tiếp hiện có hoặc Caddy nếu
chưa có. Chỉ mở cổng phục vụ cần thiết; PostgreSQL chỉ nhận kết nối nội
bộ. Tắt chế độ gỡ lỗi, cấu hình tên miền được phép và bảo vệ phiên cùng
yêu cầu ghi. Chỉ tin thông tin chuyển tiếp từ bộ chuyển tiếp đã cấu
hình. Không công khai tài liệu API hoặc trang vận hành khi chưa qua
kiểm tra quyền tương ứng.

Các bước xác minh thuộc những mốc triển khai sau:

1. Xác nhận máy chủ, tên miền, nguồn thanh toán và hạn mức API thực tế.
2. Dựng môi trường từ sạch; kiểm tra quyền, tiền và cạnh tranh trước LLM.
3. Chạy bộ 20 ca với Gemma 4; ghi chất lượng, độ trễ và hạn mức gặp phải.
4. Đo chi phí và số lượt trên bộ phát triển trước bộ 200 ca nghiệm thu.
5. Đo tải năm người dùng; điều chỉnh cấu hình máy chủ từ số đo.
6. Kiểm tra khởi động lại và khôi phục từ bản sao ngoài vùng lưu dữ liệu.

S-04 và S-05 hoàn thành ở mức quyết định, thiết kế và ghi rõ phần chưa
biết. Các mục này không xác nhận mô hình, hạ tầng hoặc ứng dụng đã chạy.
