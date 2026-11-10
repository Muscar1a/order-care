"""Tạo kho chính sách thương mại điện tử Amazon phiên bản AMAZON-1.0 song ngữ Việt/Anh.

Bao gồm:
1. Đầy đủ các nhóm tài liệu nghiệp vụ:
   - returns: Đổi trả tổng thể và các ngành hàng đặc biệt.
   - refunds: Kênh và thời hạn hoàn tiền.
   - shipping_and_delivery: Xử lý giao trễ và cam kết thời gian.
   - package_exceptions: Thất lạc kiện hàng, giao thiếu hàng, hàng không thể phát.
   - seller_marketplace: Quy định nhà bán hàng thứ ba và bảo vệ A-to-z Guarantee.
   - order_management_and_terms: Hủy đơn, chuyển quyền sở hữu và rủi ro.
2. Mã hóa mã điều khoản chuẩn hóa (AMZ-...).
3. Song ngữ Anh - Việt đối ứng từng câu.
4. Mã băm toàn vẹn SHA-256 cho từng điều khoản và toàn bộ gói phát hành.
5. Tạo tệp JSON trung tâm `data/policies/policy_corpus.json` và các tệp Markdown trong `data/policies/en` và `data/policies/vi`.
"""

import hashlib
import json
import sys
from datetime import UTC, datetime
from pathlib import Path

if sys.stdout and hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

ROOT_DIR = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT_DIR / "data"
POLICIES_DIR = DATA_DIR / "policies"
EN_DIR = POLICIES_DIR / "en"
VI_DIR = POLICIES_DIR / "vi"

POLICIES_DIR.mkdir(parents=True, exist_ok=True)
EN_DIR.mkdir(parents=True, exist_ok=True)
VI_DIR.mkdir(parents=True, exist_ok=True)

EFFECTIVE_FROM = "2016-01-01T00:00:00Z"
EFFECTIVE_TO = "2030-12-31T23:59:59Z"
POLICY_VERSION = "AMAZON-1.0"

DOCUMENTS = [
    {
        "doc_id": "returns",
        "title_vi": "Chính sách Đổi trả Hàng hóa (Amazon Return Policy)",
        "title_en": "Amazon Product Return Policy",
        "clauses": [
            {
                "clause_id": "AMZ-RET-STD-30D",
                "title_vi": "Thời hạn đổi trả tiêu chuẩn 30 ngày",
                "title_en": "Standard 30-Day Return Window",
                "rule_ref": "POL-AMZ-RET-01",
                "text_vi": "Khách hàng được quyền trả lại phần lớn các sản phẩm đã mua trên sàn trong vòng 30 ngày kể từ ngày nhận hàng thực tế, miễn là sản phẩm còn nguyên vẹn trong tình trạng ban đầu hoặc chưa qua sử dụng. Khoản tiền hoàn trả sẽ được chuyển sau khi kho hàng tiếp nhận và kiểm định kiện hàng.",
                "text_en": "Customers may return most items purchased on the marketplace within 30 days of actual delivery receipt, provided the items remain in original, unused condition. Refunds will be issued once the fulfillment center receives and inspects the return package.",
            },
            {
                "clause_id": "AMZ-RET-HOLIDAY",
                "title_vi": "Khung thời gian đổi trả mở rộng mùa lễ hội",
                "title_en": "Holiday Season Extended Return Window",
                "rule_ref": "POL-AMZ-RET-02",
                "text_vi": "Đối với các đơn hàng mua trong mùa lễ hội cuối năm (từ 01 tháng 11 đến 31 tháng 12), thời hạn đổi trả được tự động kéo dài đến hết ngày 31 tháng 01 của năm tiếp theo. Các sản phẩm công nghệ cao cụ thể áp dụng gia hạn đến ngày 15 tháng 01.",
                "text_en": "For eligible purchases made during the holiday season between November 1 and December 31, the standard return window is automatically extended through January 31 of the following year. Specific high-tech electronics are eligible for return through January 15.",
            },
            {
                "clause_id": "AMZ-RET-ELEC-15D",
                "title_vi": "Hạn mức đổi trả 15 ngày cho đồ điện tử và máy tính",
                "title_en": "15-Day Return Window for Electronics and Computers",
                "rule_ref": "POL-AMZ-RET-03",
                "text_vi": "Các sản phẩm điện tử tiêu dùng gồm máy tính xách tay, máy tính bảng, điện thoại di động và phụ kiện phần cứng cao cấp có thời hạn đổi trả giới hạn trong 15 ngày kể từ ngày giao hàng. Thiết bị phải được xóa sạch dữ liệu cá nhân trước khi đóng gói gửi trả.",
                "text_en": "Consumer electronics including laptops, tablets, mobile phones, and premium hardware accessories are subject to a 15-day return window from delivery receipt. All personal data and account locks must be completely removed prior to return dispatch.",
            },
            {
                "clause_id": "AMZ-RET-DIG-7D",
                "title_vi": "Hủy giao dịch nội dung số vô ý trong 7 ngày",
                "title_en": "7-Day Return Window for Accidental Digital Purchases",
                "rule_ref": "POL-AMZ-RET-04",
                "text_vi": "Sách điện tử số hoặc bản nhạc số vô tình bị đặt lệnh mua có thể được hủy và hoàn tiền trong vòng 7 ngày kể từ lúc thanh toán, với điều kiện nội dung số đó chưa được đọc hoặc chưa tải xuống thiết bị.",
                "text_en": "Accidental digital book or digital music purchases may be cancelled for a full refund within 7 days of purchase, provided the digital content has not been downloaded or substantially consumed.",
            },
            {
                "clause_id": "AMZ-RET-NONRET",
                "title_vi": "Danh mục hàng hóa không hỗ trợ đổi trả",
                "title_en": "Non-Returnable Products and Exclusions",
                "rule_ref": "POL-AMZ-RET-05",
                "text_vi": "Hệ thống từ chối đổi trả tự phục vụ đối với các mặt hàng gồm: vật liệu nguy hiểm, chất lỏng dễ cháy, thẻ quà tặng đã kích hoạt, sản phẩm tươi sống bảo quản ngắn ngày và các sản phẩm phần mềm đã mở niêm phong khóa bản quyền.",
                "text_en": "Self-service returns are strictly prohibited for hazardous materials, flammable liquids, activated prepaid gift cards, perishable grocery items, and unpacked digital software licenses with unsealed product keys.",
            },
            {
                "clause_id": "AMZ-RET-FREE-DROP",
                "title_vi": "Điểm gửi hàng trả lại miễn phí (Drop-off)",
                "title_en": "Free Return Drop-off Locations and Carriers",
                "rule_ref": "POL-AMZ-RET-06",
                "text_vi": "Người mua được miễn phí cước vận chuyển gửi trả hàng khi lựa chọn gửi kiện hàng tại các điểm gửi đối tác được chỉ định (bưu cục liên kết, tủ nhận hàng tự động hoặc siêu thị đối tác) mà không bắt buộc phải tự in nhãn vận đơn.",
                "text_en": "Customers receive complimentary prepaid return shipping when selecting designated authorized drop-off partner locations (partner lockers, retail counters, or drop boxes) without needing to print mailing labels in advance.",
            },
            {
                "clause_id": "AMZ-RET-DEFECT",
                "title_vi": "Đổi mới miễn phí cho hàng lỗi hỏng do sản xuất",
                "title_en": "Free Replacement for Defective or Damaged Items",
                "rule_ref": "POL-AMZ-RET-07",
                "text_vi": "Nếu sản phẩm nhận được bị nứt vỡ, móp méo do vận chuyển hoặc không hoạt động do lỗi kỹ thuật, khách hàng được quyền yêu cầu gửi sản phẩm thay thế hoàn toàn miễn phí ngay lập tức mà không cần chờ hàng lỗi về kho.",
                "text_en": "If a delivered item arrives broken, transit-damaged, or defective upon arrival, the customer is entitled to request a free identical replacement dispatched immediately before the defective unit arrives back at the warehouse.",
            },
            {
                "clause_id": "AMZ-RET-APPAREL-SHOES",
                "title_vi": "Đổi trả miễn phí thời trang, quần áo và giày dép",
                "title_en": "Free Returns for Fashion, Apparel and Shoes",
                "rule_ref": "POL-AMZ-RET-08",
                "text_vi": "Các sản phẩm thời trang, quần áo, phụ kiện và giày dép được hỗ trợ mặc thử tại nhà và đổi trả hoàn toàn miễn phí trong vòng 30 ngày. Sản phẩm phải còn nguyên tem mác, nhãn bảo vệ và không có vết bẩn hoặc mùi lạ.",
                "text_en": "Clothing, shoes, jewelry, and fashion accessories are eligible for home try-on and 100% free returns within 30 days. Returned items must retain all original tags, manufacturer packaging, and remain unwashed without stains or odors.",
            },
            {
                "clause_id": "AMZ-RET-BEAUTY-HYGIENE",
                "title_vi": "Quy định niêm phong mỹ phẩm và đồ chăm sóc cá nhân",
                "title_en": "Unopened Seal Rule for Cosmetics and Personal Care",
                "rule_ref": "POL-AMZ-RET-09",
                "text_vi": "Mỹ phẩm, son môi, kem dưỡng da và đồ dùng vệ sinh cá nhân vì lý do an toàn sức khỏe chỉ được chấp nhận đổi trả khi còn nguyên tem niêm phong và chưa từng bị mở nắp sử dụng.",
                "text_en": "Cosmetics, makeup, skincare formulas, and personal hygiene products are returnable only if unsealed, unopened, and unused due to public health and safety regulations.",
            },
            {
                "clause_id": "AMZ-RET-GROCERY-PERISH",
                "title_vi": "Thực phẩm tươi sống và thức ăn thú cưng",
                "title_en": "Perishable Groceries and Pet Food Refund Policy",
                "rule_ref": "POL-AMZ-RET-10",
                "text_vi": "Hàng thực phẩm tươi sống, hoa quả tươi và thức ăn cho thú cưng bị dập nát hoặc hư hỏng sẽ được hoàn tiền trực tiếp mà khách hàng không cần phải gửi trả lại bưu kiện về kho.",
                "text_en": "Perishable groceries, fresh produce, and refrigerated pet foods arriving damaged or spoiled are refunded directly to the customer account without requiring physical return shipment.",
            },
            {
                "clause_id": "AMZ-RET-BABY-90D",
                "title_vi": "Hạn mức đổi trả 90 ngày cho đồ dùng mẹ và bé",
                "title_en": "Extended 90-Day Return Window for Baby Products",
                "rule_ref": "POL-AMZ-RET-11",
                "text_vi": "Các sản phẩm mẹ và bé, xe đẩy, nôi cũi và đồ sơ sinh mua từ danh sách đăng ký quà tặng hoặc trực tiếp từ sàn được hưởng thời hạn đổi trả mở rộng lên tới 90 ngày kể từ ngày giao hàng.",
                "text_en": "Baby registry items, strollers, cribs, and infant care supplies purchased directly from marketplace retail enjoy an extended 90-day return eligibility window from the delivery receipt date.",
            },
            {
                "clause_id": "AMZ-RET-LARGE-HEAVY",
                "title_vi": "Điều xe tải lấy hàng tận nhà cho hàng cồng kềnh",
                "title_en": "Scheduled Carrier Pickup for Large and Bulky Items",
                "rule_ref": "POL-AMZ-RET-12",
                "text_vi": "Đối với các sản phẩm cồng kềnh như tivi trên 50 inch, tủ lạnh, máy giặt hoặc máy tập thể dục, hệ thống sẽ điều phối xe tải chuyên dụng của hãng vận chuyển đến bốc dỡ tận nhà theo lịch hẹn miễn phí.",
                "text_en": "For oversized heavy goods such as 50-inch-plus TVs, refrigerators, washing machines, or fitness treadmills, logistics partners dispatch specialized freight teams for complimentary scheduled doorstep pickup.",
            },
            {
                "clause_id": "AMZ-RET-CUSTOM-MADE",
                "title_vi": "Hàng khắc tên đặt làm theo yêu cầu cá nhân hóa",
                "title_en": "Customized and Personalized Products Policy",
                "rule_ref": "POL-AMZ-RET-13",
                "text_vi": "Các mặt hàng được khắc tên cá nhân, in ấn hình ảnh riêng hoặc may đo theo số đo của khách không hỗ trợ đổi trả theo nhu cầu cá nhân, trừ trường hợp sản phẩm bị lỗi in sai chính tả do lỗi người bán.",
                "text_en": "Customized goods featuring personalized inscriptions, bespoke embroidery, or custom photograph printing are non-returnable for change of mind, unless defective or bearing spelling errors caused by the merchant.",
            },
            {
                "clause_id": "AMZ-RET-INTL",
                "title_vi": "Đổi trả đơn hàng vận chuyển quốc tế",
                "title_en": "International Returns and Customs Clearance",
                "rule_ref": "POL-AMZ-RET-08",
                "text_vi": "Đơn hàng xuyên biên giới được áp dụng thời hạn trả hàng 30 ngày. Phí thông quan và thuế nhập khẩu đã thu ban đầu sẽ được hoàn trả đầy đủ cùng tiền hàng khi lỗi phát sinh từ phía người bán hoặc đơn vị vận chuyển.",
                "text_en": "Cross-border international orders follow the standard 30-day return policy. Prepaid customs duties and import taxes are reimbursed alongside the item price when return reasons result from merchant error or damaged shipment.",
            },
        ],
    },
    {
        "doc_id": "refunds",
        "title_vi": "Chính sách Hoàn tiền & Thời hạn Thanh toán (Amazon Refunds)",
        "title_en": "Amazon Refund and Reimbursement Policy",
        "clauses": [
            {
                "clause_id": "AMZ-REF-TIME-CARD",
                "title_vi": "Thời hạn hoàn tiền qua thẻ tín dụng và thẻ ghi nợ",
                "title_en": "Credit and Debit Card Refund Processing Timelines",
                "rule_ref": "POL-AMZ-REF-01",
                "text_vi": "Tiền hoàn về thẻ tín dụng mất từ 3 đến 5 ngày làm việc để ngân hàng ghi nhận số dư. Đối với thẻ ghi nợ nội địa, thời gian xử lý kéo dài tối đa 10 ngày làm việc kể từ thời điểm hệ thống phê duyệt lệnh hoàn tiền.",
                "text_en": "Credit card refunds take 3 to 5 business days for financial institutions to post funds. Domestic debit card refunds require up to 10 business days from the moment the server records the finalized refund authorization.",
            },
            {
                "clause_id": "AMZ-REF-TIME-GIFT",
                "title_vi": "Thời hạn hoàn tiền qua số dư Thẻ quà tặng",
                "title_en": "Amazon Gift Card Balance Refund Timeline",
                "rule_ref": "POL-AMZ-REF-02",
                "text_vi": "Khi khách hàng đồng ý nhận tiền hoàn qua Thẻ quà tặng (Gift Card) hoặc số dư tài khoản mua sắm, khoản tiền sẽ sẵn sàng để sử dụng ngay trong vòng từ 2 đến 3 giờ sau khi yêu cầu được chấp thuận.",
                "text_en": "When a customer selects refund reimbursement to an Amazon Gift Card balance, the full amount becomes available to spend within 2 to 3 hours following refund approval.",
            },
            {
                "clause_id": "AMZ-REF-INSTANT",
                "title_vi": "Cơ chế hoàn tiền tức thì trước khi nhận hàng về kho",
                "title_en": "Instant Refund Mechanism Prior to Return Receipt",
                "rule_ref": "POL-AMZ-REF-03",
                "text_vi": "Đối với các khách hàng có lịch sử tín nhiệm cao, hệ thống kích hoạt lệnh hoàn tiền ngay khi đơn vị vận chuyển quét mã bưu kiện gửi trả lần đầu tiên tại bưu cục, mà không cần chờ hàng chuyển về tận kho trung tâm.",
                "text_en": "For qualifying accounts in good standing, instant refunds are issued immediately upon the initial carrier drop-off physical scan, without waiting for the parcel to arrive at the central fulfillment warehouse.",
            },
            {
                "clause_id": "AMZ-REF-RESTOCK",
                "title_vi": "Khấu trừ phí tái kho cho hàng đã qua sử dụng",
                "title_en": "Restocking Fees and Diminished Value Deductions",
                "rule_ref": "POL-AMZ-REF-04",
                "text_vi": "Trường hợp sản phẩm bị gửi trả trễ hạn quy định, thiếu phụ kiện gốc hoặc có dấu hiệu hao mòn do sử dụng sai mục đích, hệ thống có quyền khấu trừ phí hoàn kho từ 20% đến 50% giá trị sản phẩm trước khi chi trả.",
                "text_en": "If returned goods are dispatched beyond designated deadlines, missing original components, or show customer-induced damage, a restocking fee deduction ranging from 20% to 50% may be applied against the refunded principal.",
            },
            {
                "clause_id": "AMZ-REF-SHIP-FEE",
                "title_vi": "Điều kiện hoàn lại phí vận chuyển ban đầu",
                "title_en": "Original Shipping Fee Reimbursement Eligibility",
                "rule_ref": "POL-AMZ-REF-05",
                "text_vi": "Phí vận chuyển giao hàng ban đầu chỉ được hoàn lại 100% nếu toàn bộ đơn hàng bị lỗi do nhà sản xuất, hàng giao sai mô tả hoặc toàn bộ kiện hàng bị giao trễ vượt hạn cam kết.",
                "text_en": "Original outbound shipping charges are reimbursed in full only when the return is caused by seller error, defective merchandise, or when the entire shipment breached guaranteed delivery milestones.",
            },
            {
                "clause_id": "AMZ-REF-PROMO",
                "title_vi": "Xử lý phiếu giảm giá và mã khuyến mãi khi hoàn tiền",
                "title_en": "Promotional Certificates and Voucher Deductions",
                "rule_ref": "POL-AMZ-REF-06",
                "text_vi": "Các phiếu giảm giá khuyến mãi hoặc mã voucher trừ thẳng vào đơn hàng sẽ không được quy đổi thành tiền mặt khi hoàn trả. Số tiền thực tế khách hàng thanh toán là số tiền tối đa được phép bồi hoàn.",
                "text_en": "Promotional vouchers and coupon discounts applied to order totals are non-refundable in cash. The net amount actually charged to the customer constitutes the strict upper limit for any financial refund.",
            },
            {
                "clause_id": "AMZ-REF-CHECKING-ACCT",
                "title_vi": "Thời hạn hoàn tiền về tài khoản ngân hàng trực tiếp",
                "title_en": "Direct Checking Account Bank Transfer Refund Timeline",
                "rule_ref": "POL-AMZ-REF-07",
                "text_vi": "Trường hợp thanh toán qua chuyển khoản tài khoản ngân hàng trực tiếp (ACH), tiền hoàn trả sẽ được chuyển vào tài khoản thanh toán của khách hàng trong vòng 7 đến 10 ngày làm việc sau khi yêu cầu được duyệt.",
                "text_en": "For payments settled via direct bank account checking transfers (ACH), refund remittances are credited to the customer account within 7 to 10 business days following approval.",
            },
            {
                "clause_id": "AMZ-REF-PREPAID-CARD",
                "title_vi": "Thời hạn hoàn tiền thẻ tín dụng trả trước tối đa 30 ngày",
                "title_en": "Prepaid Credit Card Refund Timeline (Up to 30 Days)",
                "rule_ref": "POL-AMZ-REF-08",
                "text_vi": "Tiền hoàn về thẻ tín dụng trả trước phụ thuộc hoàn toàn vào ngân hàng hoặc tổ chức phát hành thẻ. Quá trình đối soát và hiển thị số dư khả dụng có thể kéo dài lên tới tối đa 30 ngày.",
                "text_en": "Refunds routed back to prepaid credit cards depend on the specific card-issuing bank. Posting balances and transaction reconciliations may require up to 30 days depending on the card issuer.",
            },
            {
                "clause_id": "AMZ-REF-REWARD-PTS",
                "title_vi": "Hoàn lại điểm thưởng thành viên trong 5 ngày làm việc",
                "title_en": "Shop with Reward Points Refund Timeline",
                "rule_ref": "POL-AMZ-REF-09",
                "text_vi": "Các đơn hàng thanh toán một phần hoặc toàn bộ bằng điểm thưởng tích lũy sẽ được hoàn trả nguyên vẹn số điểm tương ứng vào ví điểm thưởng của tài khoản trong vòng 5 ngày làm việc.",
                "text_en": "Orders purchased in whole or part utilizing accumulated membership reward points are credited back with the exact corresponding reward points to the account wallet within 5 business days.",
            },
            {
                "clause_id": "AMZ-REF-PARTIAL-RETURN",
                "title_vi": "Tính tiền hoàn theo tỷ lệ cho đơn hàng trả một phần",
                "title_en": "Partial Order Return Proportionate Calculation",
                "rule_ref": "POL-AMZ-REF-10",
                "text_vi": "Khi khách hàng chỉ gửi trả một vài sản phẩm trong đơn gồm nhiều món, số tiền hoàn trả được tính toán chuẩn xác theo giá từng dòng hàng đã thanh toán. Phí vận chuyển ban đầu sẽ không được hoàn trừ khi trả toàn bộ đơn.",
                "text_en": "When a customer returns only select items from a multi-item shipment, the refund is calculated proportionally based strictly on individual line item unit prices. Original shipping fees are not refunded unless the entire shipment is returned.",
            },
            {
                "clause_id": "AMZ-REF-TAX-ADJUST",
                "title_vi": "Tự động điều chỉnh hoàn lại thuế giá trị gia tăng",
                "title_en": "Sales Tax and VAT Automatic Adjustment on Refunds",
                "rule_ref": "POL-AMZ-REF-11",
                "text_vi": "Mọi khoản tiền hoàn lại cho sản phẩm sẽ tự động tính toán kèm theo phần thuế giá trị gia tăng (VAT) hoặc thuế bán lẻ tương ứng đã thu của sản phẩm đó theo luật thuế hiện hành.",
                "text_en": "All refunded product amounts automatically recalculate and include the proportional sales taxes, consumption taxes, or VAT collected on those respective items in accordance with applicable tax regulations.",
            },
        ],
    },
    {
        "doc_id": "shipping_and_delivery",
        "title_vi": "Chính sách Giao nhận & Giao trễ (Amazon Shipping)",
        "title_en": "Amazon Shipping and Late Delivery Policy",
        "clauses": [
            {
                "clause_id": "AMZ-SHIP-LATE-48H",
                "title_vi": "Quy tắc chờ 48 giờ khi đơn hàng trễ hạn dự kiến",
                "title_en": "48-Hour Waiting Period for Late Deliveries",
                "rule_ref": "POL-AMZ-SHIP-01",
                "text_vi": "Khi ngày nghiệp vụ vượt quá ngày hẹn giao hàng dự kiến mà kiện hàng chưa tới, khách hàng cần theo dõi mã vận đơn và chờ thêm tối đa 48 giờ. Phần lớn các bưu kiện gặp trở ngại giao thông hoặc thời tiết sẽ được phát thành công trong khung thời gian này.",
                "text_en": "When an order does not arrive by the estimated delivery date, customers are advised to track the consignment and wait up to 48 hours. Most transit-delayed packages arrive safely within this 48-hour buffer window.",
            },
            {
                "clause_id": "AMZ-SHIP-LATE-30D",
                "title_vi": "Thời hạn 30 ngày để gửi khiếu nại giao trễ sau 48 giờ",
                "title_en": "30-Day Customer Support Window Following Late Deliveries",
                "rule_ref": "POL-AMZ-SHIP-02",
                "text_vi": "Nếu sau 48 giờ kể từ ngày hẹn giao mà vẫn chưa nhận được hàng, khách hàng có quyền liên hệ bộ phận Chăm sóc khách hàng trong vòng 30 ngày để yêu cầu điều tra vận chuyển, giao bù hoặc hoàn tiền toàn phần.",
                "text_en": "If an order remains unreceived after 48 hours past the estimated delivery date, the customer possesses a 30-day window to contact customer service for parcel investigation, reshipment, or full refund compensation.",
            },
            {
                "clause_id": "AMZ-SHIP-GUARANTEE",
                "title_vi": "Hoàn 100% phí giao hàng cho đơn giao trễ ngày cam kết",
                "title_en": "Guaranteed Delivery Date Shipping Fee Refund",
                "rule_ref": "POL-AMZ-SHIP-03",
                "text_vi": "Đối với các đơn hàng sử dụng dịch vụ giao hàng có cam kết ngày giờ cụ thể (Guaranteed Delivery) mà kiện hàng không được giao đúng hạn, hệ thống hoàn trả 100% chi phí vận chuyển mà khách hàng đã thanh toán cho đơn hàng đó.",
                "text_en": "For orders placed with a guaranteed delivery timeframe that fails to meet delivery targets, the customer qualifies for an immediate 100% refund of the paid outbound shipping charges.",
            },
            {
                "clause_id": "AMZ-SHIP-CARRIER",
                "title_vi": "Thông tin tra cứu thời gian thực từ hãng vận chuyển",
                "title_en": "Carrier Tracking Updates and Exception Notifications",
                "rule_ref": "POL-AMZ-SHIP-04",
                "text_vi": "Hệ thống liên tục cập nhật vị trí kiện hàng theo mốc quét từ đơn vị vận chuyển đối tác. Khi phát hiện sự cố gián đoạn do thiên tai hoặc phong tỏa đường sá, thông báo sẽ được gửi trực tiếp tới hòm thư của khách.",
                "text_en": "The tracking center synchronizes real-time scan events directly from courier partners. Whenever severe weather or logistics disruption occurs, automated exception alerts are dispatched directly to the customer account.",
            },
            {
                "clause_id": "AMZ-SHIP-SPLIT",
                "title_vi": "Giao hàng nhiều đợt cho đơn có nhiều sản phẩm",
                "title_en": "Split Shipments and Multi-Item Fulfillment",
                "rule_ref": "POL-AMZ-SHIP-05",
                "text_vi": "Đơn hàng gồm nhiều mặt hàng khác nhau có thể được tách thành nhiều kiện giao riêng lẻ từ các trung tâm phân phối khác nhau mà không làm phát sinh thêm bất kỳ chi phí vận chuyển nào đối với khách hàng.",
                "text_en": "Orders containing multiple product lines may be fulfilled in separate consignments from different regional distribution centers without imposing any additional freight surcharge onto the customer.",
            },
            {
                "clause_id": "AMZ-SHIP-SIGNATURE",
                "title_vi": "Yêu cầu ký nhận trực tiếp cho đơn hàng giá trị cao",
                "title_en": "Direct Signature Required on High-Value Orders",
                "rule_ref": "POL-AMZ-SHIP-06",
                "text_vi": "Để phòng ngừa mất cắp, các đơn hàng chứa thiết bị đắt tiền có giá trị từ 500 USD trở lên bắt buộc phải có chữ ký xác nhận trực tiếp của người lớn tại thời điểm phát hàng và không cho phép để trước cửa.",
                "text_en": "To safeguard high-value merchandise, consignments containing expensive electronics valued at $500 or more strictly require an in-person adult signature upon delivery, prohibiting unattended doorstep drop-offs.",
            },
            {
                "clause_id": "AMZ-SHIP-SAFE-PLACE",
                "title_vi": "Chụp ảnh tại cửa làm bằng chứng khi giao hàng an toàn",
                "title_en": "Photo on Delivery and Safe Place Proof of Delivery",
                "rule_ref": "POL-AMZ-SHIP-07",
                "text_vi": "Khi khách hàng yêu cầu để gói hàng tại vị trí an toàn trước cửa nhà, tài xế giao hàng sẽ chụp ảnh rõ nét vị trí đặt kiện hàng để cập nhật vào tài khoản làm bằng chứng giao nhận minh bạch.",
                "text_en": "When unattended delivery to a designated safe place is authorized, courier drivers capture a clear digital photograph showing the exact placement of the parcel, viewable in the delivery tracking portal.",
            },
            {
                "clause_id": "AMZ-SHIP-LOCKER-3D",
                "title_vi": "Hạn lưu bưu kiện 3 ngày tại tủ tự động Amazon Locker",
                "title_en": "Amazon Locker 3-Day Pickup Holding Limit",
                "rule_ref": "POL-AMZ-SHIP-08",
                "text_vi": "Kiện hàng được giao đến tủ nhận hàng tự động (Locker) sẽ được giữ an toàn trong 3 ngày dương lịch. Nếu quá 3 ngày khách không tới nhập mã lấy hàng, bưu kiện sẽ tự động hoàn kho và hoàn lại 100% tiền.",
                "text_en": "Packages delivered to automated self-service Lockers are securely retained for 3 calendar days. If unclaimed after 3 days, items are automatically returned to the fulfillment center with a full refund.",
            },
            {
                "clause_id": "AMZ-SHIP-WEATHER-DELAY",
                "title_vi": "Quy trình vận chuyển trong điều kiện thiên tai bất khả kháng",
                "title_en": "Severe Weather and Force Majeure Logistics Protocols",
                "rule_ref": "POL-AMZ-SHIP-09",
                "text_vi": "Trong các tình huống bão tuyết, ngập lụt hoặc tình trạng khẩn cấp địa phương, cam kết ngày giao hàng được tạm hoãn mà không tính lỗi cho bên vận chuyển cho đến khi các tuyến giao thông chính được khôi phục an toàn.",
                "text_en": "During extreme blizzards, floods, or civil emergencies, guaranteed delivery timelines are temporarily suspended without courier penalty until transportation arteries are certified safe for transit resumption.",
            },
            {
                "clause_id": "AMZ-SHIP-REROUTE",
                "title_vi": "Giới hạn đổi địa chỉ nhận sau khi kiện hàng đã rời kho",
                "title_en": "Rerouting and Address Change Restrictions in Transit",
                "rule_ref": "POL-AMZ-SHIP-10",
                "text_vi": "Khi kiện hàng đã được bàn giao cho đối tác vận chuyển, hệ thống chặn việc thay đổi địa chỉ nhận hàng nhằm ngăn ngừa gian lận. Khách hàng có thể liên hệ tổng đài hãng vận chuyển để yêu cầu giữ kiện tại bưu cục gần nhất.",
                "text_en": "Once a parcel is in transit with the shipping carrier, destination address modifications are disabled to prevent redirection fraud. Customers may request carrier hold-for-pickup at the nearest local depot.",
            },
        ],
    },
    {
        "doc_id": "package_exceptions",
        "title_vi": "Xử lý Sự cố Kiện hàng (Package Exceptions)",
        "title_en": "Amazon Package Exceptions and Lost Shipments",
        "clauses": [
            {
                "clause_id": "AMZ-EXC-MISSING-DEL",
                "title_vi": "Xử lý kiện hàng báo giao thành công nhưng chưa nhận",
                "title_en": "Missing Package Showing as Delivered (36-Hour Rule)",
                "rule_ref": "POL-AMZ-EXC-01",
                "text_vi": "Khi mã vận đơn cập nhật trạng thái đã giao nhưng khách hàng chưa nhận được, người nhận cần kiểm tra khu vực nhận hàng an toàn, hỏi người thân hoặc hàng xóm và chờ thêm 36 giờ đề phòng nhân viên giao hàng quét mã sớm trước khi phát.",
                "text_en": "If tracking indicates a delivered status but the parcel cannot be found, recipients must check surrounding secure spots, verify with neighbors, and allow up to 36 hours for premature carrier scan reconciliations.",
            },
            {
                "clause_id": "AMZ-EXC-MISSING-ITEM",
                "title_vi": "Xử lý kiện hàng bị thiếu sản phẩm bên trong",
                "title_en": "Missing Item from an Opened Package",
                "rule_ref": "POL-AMZ-EXC-02",
                "text_vi": "Trường hợp mở hộp hàng và phát hiện thiếu một hoặc nhiều sản phẩm so với phiếu đóng gói, khách hàng cần thông báo sự cố trong vòng 7 ngày làm việc để được hỗ trợ giao bù sản phẩm thiếu hoặc hoàn tiền tương ứng.",
                "text_en": "Upon discovering missing contents inside an unsealed delivery parcel, customers must notify support within 7 business days to arrange immediate free reshipment or proportionate financial reimbursement.",
            },
            {
                "clause_id": "AMZ-EXC-UNDELIV",
                "title_vi": "Kiện hàng không thể phát do sai địa chỉ hoặc vắng nhà",
                "title_en": "Undeliverable Packages Returned to Fulfillment Center",
                "rule_ref": "POL-AMZ-EXC-03",
                "text_vi": "Khi hãng vận chuyển thử phát hàng nhiều lần không thành công hoặc nhãn địa chỉ không đầy đủ, kiện hàng sẽ tự động chuyển hoàn về kho của sàn. Bưu kiện không thể phát chuyển sang trạng thái kết thúc hành trình.",
                "text_en": "When delivery carriers fail multiple contact attempts or encounter incomplete destination addresses, parcels are routed back to the fulfillment warehouse as strictly undeliverable consignments.",
            },
            {
                "clause_id": "AMZ-EXC-UNDELIV-REF",
                "title_vi": "Tự động hoàn tiền toàn bộ cho đơn không thể phát",
                "title_en": "Automatic Full Refund for Undeliverable Shipments",
                "rule_ref": "POL-AMZ-EXC-04",
                "text_vi": "Ngay khi kiện hàng không thể phát được hoàn trả nhập kho thành công, hệ thống tự động xử lý hoàn lại 100% tiền hàng và phí vận chuyển cho khách hàng. Đơn hàng không thể phát lại mà khách cần tạo đơn mới nếu vẫn có nhu cầu.",
                "text_en": "As soon as an undeliverable package is checked in at the fulfillment warehouse, the platform automatically issues a full 100% refund covering items and freight. Packages cannot be re-forwarded; customers must place a fresh order.",
            },
            {
                "clause_id": "AMZ-EXC-DAMAGED-BOX",
                "title_vi": "Bảo hiểm rách vỡ và hư hỏng bao bì trong quá trình vận chuyển",
                "title_en": "Transit Damage and Protective Packaging Warranty",
                "rule_ref": "POL-AMZ-EXC-05",
                "text_vi": "Khách hàng có quyền từ chối nhận hàng nếu quan sát thấy thùng hàng bên ngoài bị ướt, thủng hoặc móp méo nghiêm trọng. Nhân viên giao nhận sẽ lập biên bản và hệ thống tự động hủy đơn bồi hoàn.",
                "text_en": "Recipients have the explicit right to reject receipt if the outer shipping carton shows severe transit destruction, soaking, or punctures. Couriers log the exception and the system triggers automated full reimbursement.",
            },
            {
                "clause_id": "AMZ-EXC-PORCH-PIRACY",
                "title_vi": "Điều tra mất cắp tại ngưỡng cửa sau khi phát hàng",
                "title_en": "Stolen Package Investigation and Security Verifications",
                "rule_ref": "POL-AMZ-EXC-06",
                "text_vi": "Nếu khách hàng nghi ngờ kiện hàng bị đánh cắp trước cửa sau khi giao thành công, bộ phận bảo an sàn sẽ đối soát dữ liệu định vị GPS của xe giao hàng và ảnh chụp hiện trường để tiến hành gửi lại hàng hoặc bồi thường.",
                "text_en": "If a delivered parcel is suspected stolen from doorstep premises, platform security cross-references driver GPS geo-stamps and delivery photo records to issue an authorized replacement or courtesy restitution.",
            },
            {
                "clause_id": "AMZ-EXC-WRONG-ITEM",
                "title_vi": "Nhận nhầm kiện hàng của người khác hoặc sai sản phẩm hoàn toàn",
                "title_en": "Wrong Item Received Return and Free Recall Protocols",
                "rule_ref": "POL-AMZ-EXC-07",
                "text_vi": "Trường hợp nhận nhầm gói hàng mang tên người nhận khác hoặc hoàn toàn sai chủng loại, khách hàng chỉ cần chụp ảnh nhãn dán gói hàng. Sàn sẽ lập tức giao đơn hàng đúng và điều nhân viên qua thu hồi kiện nhầm miễn phí.",
                "text_en": "If an entirely incorrect item or another customer's parcel is received, photographing the package label triggers immediate expedited reshipment of the correct merchandise alongside complimentary carrier retrieval of the erroneous package.",
            },
            {
                "clause_id": "AMZ-EXC-LEAKING-HAZARD",
                "title_vi": "Xử lý hàng vỡ đổ chất lỏng hoặc hóa chất nguy hại",
                "title_en": "Damaged Hazardous Liquids and Safe Disposal Guidelines",
                "rule_ref": "POL-AMZ-EXC-08",
                "text_vi": "Đối với các sản phẩm tẩy rửa, chất lỏng gia dụng hoặc thủy tinh bị vỡ nát rò rỉ trong hộp, khách hàng được yêu cầu tiêu hủy an toàn tại chỗ và không được gửi ngược qua đường bưu điện vì lý do an toàn vận tải.",
                "text_en": "For leaking chemical detergents or shattered glassware compromised in transit, customers are instructed to safely dispose of the hazard locally rather than re-mailing compromised parcels through postal networks.",
            },
            {
                "clause_id": "AMZ-EXC-PARTIAL-DEL",
                "title_vi": "Kiểm tra tình trạng đơn hàng giao nhiều kiện cách ngày",
                "title_en": "Multi-Box Shipment Delivery Sequence Tracking",
                "rule_ref": "POL-AMZ-EXC-09",
                "text_vi": "Khi một đơn hàng có nhiều mã vận đơn cho từng thùng hàng riêng biệt, các thùng hàng có thể đến vào các khung giờ khác nhau. Khách hàng theo dõi từng kiện độc lập trên cổng thông tin trước khi báo thiếu hàng.",
                "text_en": "When a single order is divided across multiple tracking barcodes, individual boxes may arrive on different dates or times. Customers can verify separate consignment scans before reporting missing contents.",
            },
        ],
    },
    {
        "doc_id": "seller_marketplace",
        "title_vi": "Quy chế Người bán Thứ ba & Bảo vệ A-to-z (Marketplace & A-to-z)",
        "title_en": "Amazon Marketplace Sellers and A-to-z Guarantee",
        "clauses": [
            {
                "clause_id": "AMZ-MKT-3P-RETURN",
                "title_vi": "Tiêu chuẩn đổi trả áp dụng cho người bán bên thứ ba",
                "title_en": "Third-Party Marketplace Seller Return Baseline",
                "rule_ref": "POL-AMZ-MKT-01",
                "text_vi": "Mọi người bán bên thứ ba trên sàn giao dịch bắt buộc phải duy trì chính sách đổi trả tối thiểu tương đương với tiêu chuẩn của Amazon (chấp nhận đổi trả trong vòng 30 ngày cho hàng nguyên trạng).",
                "text_en": "All third-party marketplace merchants must maintain return policies at least equivalent to the standard Amazon return baseline, accepting returns within 30 days for items maintained in original condition.",
            },
            {
                "clause_id": "AMZ-MKT-ATOZ-COVER",
                "title_vi": "Phạm vi bảo vệ của cam kết A-to-z Guarantee",
                "title_en": "A-to-z Guarantee Comprehensive Buyer Protection",
                "rule_ref": "POL-AMZ-MKT-02",
                "text_vi": "Cam kết bảo đảm A-to-z bảo vệ người mua khi mua hàng từ người bán độc lập nếu: hàng không được giao sau 3 ngày kể từ ngày hẹn tối đa, sản phẩm nhận được khác xa mô tả, hoặc người bán từ chối giải quyết bồi hoàn hợp lý.",
                "text_en": "The A-to-z Guarantee safeguards buyers purchasing from independent sellers when goods fail to arrive 3 days past maximum estimates, delivered items materially differ from descriptions, or merchants wrongfully deny valid refund requests.",
            },
            {
                "clause_id": "AMZ-MKT-ATOZ-TIMELINE",
                "title_vi": "Điều kiện và thời hạn nộp yêu cầu A-to-z Guarantee",
                "title_en": "A-to-z Guarantee Claim Timelines and Filing Criteria",
                "rule_ref": "POL-AMZ-MKT-03",
                "text_vi": "Người mua phải liên hệ với người bán trước và chờ 48 giờ để người bán phản hồi. Nếu không thỏa đáng, khách hàng có 90 ngày kể từ ngày ước tính giao hàng tối đa để nộp hồ sơ yêu cầu sàn can thiệp chi trả bồi thường.",
                "text_en": "Buyers must first contact the merchant and allow 48 hours for dispute resolution. If unresolved, customers have 90 days from the maximum estimated delivery date to submit a formal A-to-z claim for direct intervention.",
            },
            {
                "clause_id": "AMZ-MKT-GIFT-RET",
                "title_vi": "Đổi trả quà tặng bảo đảm bí mật thông tin người tặng",
                "title_en": "Gift Returns and Giver Privacy Protection",
                "rule_ref": "POL-AMZ-MKT-04",
                "text_vi": "Người nhận quà có thể tự thực hiện đổi trả sản phẩm quà tặng bằng cách nhập mã đơn hàng gồm 17 chữ số hoặc mã hóa đơn quà tặng. Hệ thống cam kết không gửi bất kỳ thông báo hay email nào tới người tặng ban đầu.",
                "text_en": "Gift recipients can return gift packages independently using the 17-digit order number or gift receipt code. The system guarantees that no notification or email regarding the return is ever dispatched to the gift giver.",
            },
            {
                "clause_id": "AMZ-MKT-GIFT-BALANCE",
                "title_vi": "Hoàn tiền đổi trả quà tặng vào tài khoản người nhận",
                "title_en": "Gift Return Proceeds Credited to Recipient Gift Balance",
                "rule_ref": "POL-AMZ-MKT-05",
                "text_vi": "Tiền hoàn phát sinh từ việc đổi trả quà tặng sẽ không hoàn về phương thức thanh toán của người mua ban đầu, mà được nạp trực tiếp dưới dạng Thẻ quà tặng vào tài khoản mua sắm của chính người gửi trả hàng.",
                "text_en": "Refunds originating from processed gift returns are never remitted to the original purchaser's payment card; instead, funds are loaded directly as an Amazon Gift Card balance onto the gift recipient's account.",
            },
            {
                "clause_id": "AMZ-MKT-DISPUTE-STEP",
                "title_vi": "Bước liên hệ người bán bắt buộc trước khi khiếu nại sàn",
                "title_en": "Mandatory Buyer-Seller Communication Prior to Escalation",
                "rule_ref": "POL-AMZ-MKT-06",
                "text_vi": "Khách hàng mua hàng từ người bán độc lập bắt buộc phải gửi tin nhắn qua Cổng liên lạc người mua - người bán trên hệ thống trước. Toàn bộ lịch sử tin nhắn là bằng chứng pháp lý duy nhất để sàn phân xử.",
                "text_en": "Customers purchasing from independent marketplace merchants must first utilize the Buyer-Seller Messaging Service. All correspondence logged within the secure messaging portal serves as exclusive evidence for platform arbitration.",
            },
            {
                "clause_id": "AMZ-MKT-RESTOCK-3P",
                "title_vi": "Giới hạn phí tái kho của người bán bên thứ ba",
                "title_en": "Third-Party Merchant Restocking Fee Boundaries",
                "rule_ref": "POL-AMZ-MKT-07",
                "text_vi": "Người bán bên thứ ba chỉ được thu phí tái kho nếu khách hàng trả lại hàng vì lý do đổi ý hoặc hàng bị mất giá trị do lỗi người mua. Nghiêm cấm thu phí hoàn kho nếu hàng bị lỗi kỹ thuật hoặc giao sai mô tả.",
                "text_en": "Third-party sellers may only assess restocking fees if goods are returned for buyer remorse or customer-induced damage. Restocking fees are strictly prohibited when returns stem from defective merchandise or catalog errors.",
            },
            {
                "clause_id": "AMZ-MKT-COUNTERFEIT",
                "title_vi": "Cam kết chống hàng giả và hoàn tiền ngay lập tức",
                "title_en": "Anti-Counterfeiting Commitment and Immediate Refund",
                "rule_ref": "POL-AMZ-MKT-08",
                "text_vi": "Sàn áp dụng chính sách không khoan nhượng đối với hàng giả, hàng nhái. Khi có nghi vấn hàng giả được xác thực, khách hàng được hoàn tiền 100% ngay lập tức mà không cần gửi trả sản phẩm giả lại cho người bán.",
                "text_en": "The marketplace operates a strict zero-tolerance anti-counterfeiting framework. When counterfeit goods are confirmed, customers receive immediate 100% reimbursement without being required to return counterfeit items to the rogue merchant.",
            },
            {
                "clause_id": "AMZ-MKT-WARRANTY-3P",
                "title_vi": "Trách nhiệm bảo hành tối thiểu cho hàng tân trang và đã dùng",
                "title_en": "Refurbished and Renewed Warranty Minimum Standards",
                "rule_ref": "POL-AMZ-MKT-09",
                "text_vi": "Các sản phẩm điện tử tân trang (Renewed) do người bán thứ ba phân phối phải đi kèm chế độ bảo hành tối thiểu 90 ngày. Người bán có nghĩa vụ sửa chữa miễn phí hoặc đổi máy tương đương nếu phát sinh lỗi.",
                "text_en": "Refurbished or Renewed electronic devices fulfilled by third-party sellers must include a minimum 90-day merchant warranty guarantee. Sellers must repair defects free of charge or exchange for an equivalent operational unit.",
            },
        ],
    },
    {
        "doc_id": "order_management_and_terms",
        "title_vi": "Quản lý Đơn hàng & Điều khoản Sử dụng (Orders & Terms)",
        "title_en": "Order Management Lifecycle and Conditions of Sale",
        "clauses": [
            {
                "clause_id": "AMZ-ORD-CANCEL-PRE",
                "title_vi": "Hủy đơn hàng tự phục vụ trước khi bàn giao vận chuyển",
                "title_en": "Self-Service Order Cancellation Prior to Carrier Dispatch",
                "rule_ref": "POL-AMZ-ORD-01",
                "text_vi": "Khách hàng được quyền tự hủy đơn hàng trực tuyến trên hệ thống miễn là đơn hàng chưa chuyển sang giai đoạn chuẩn bị xuất kho giao cho đối tác vận chuyển. Khoản thanh toán trước sẽ được tự động giải tỏa hoàn trả 100%.",
                "text_en": "Customers may cancel orders self-service online as long as the order has not progressed to shipping preparation for courier dispatch. Pre-authorized payment transactions are automatically released for a full 100% refund.",
            },
            {
                "clause_id": "AMZ-ORD-CANCEL-POST",
                "title_vi": "Khóa tính năng tự hủy khi đơn hàng đã bàn giao vận chuyển",
                "title_en": "Cancellation Lock Following Carrier Hand-Off",
                "rule_ref": "POL-AMZ-ORD-02",
                "text_vi": "Khi kiện hàng đã được đóng gói và bàn giao cho tài xế hoặc trung tâm khai thác bưu cục, tính năng hủy đơn bị khóa. Khách hàng cần nhận hàng và làm thủ tục gửi trả theo quy trình đổi trả hàng chuẩn.",
                "text_en": "Once parcels are dispatched and possession transfers to courier logistics facilities, the instant cancellation feature is locked. Buyers must receive the parcel and initiate regular return procedures.",
            },
            {
                "clause_id": "AMZ-ORD-STATUS-FLOW",
                "title_vi": "Vòng đời trạng thái đơn hàng chuẩn hóa",
                "title_en": "Standard Order Status Milestone Lifecycle",
                "rule_ref": "POL-AMZ-ORD-03",
                "text_vi": "Trạng thái đơn hàng tiến triển tuần tự qua các mốc: Vừa đặt (Ordered), Đã xác nhận thanh toán (Approved), Đang chuẩn bị hàng (Preparing for Dispatch), Đang vận chuyển (Dispatched) và Đã giao (Delivered).",
                "text_en": "Order statuses progress sequentially through discrete milestones: Ordered, Payment Approved, Preparing for Dispatch, Dispatched with Carrier, and Delivered to Customer.",
            },
            {
                "clause_id": "AMZ-ORD-RISK-LOSS",
                "title_vi": "Thời điểm chuyển giao rủi ro mất mát hàng hóa",
                "title_en": "Transfer of Risk of Loss and Title",
                "rule_ref": "POL-AMZ-ORD-04",
                "text_vi": "Đối với các sản phẩm do sàn vận chuyển, rủi ro mất mát và quyền sở hữu hàng hóa chỉ chính thức chuyển giao cho khách hàng tại thời điểm đơn vị vận chuyển giao thành công kiện hàng tại địa chỉ đăng ký.",
                "text_en": "For items fulfilled through marketplace logistics, title and risk of loss officially pass to the customer only upon verified physical handover of the parcel at the designated delivery address.",
            },
            {
                "clause_id": "AMZ-ORD-PRICE-ERROR",
                "title_vi": "Chính sách đối soát và xử lý sai sót giá niêm yết",
                "title_en": "Pricing Verification and Obvious Price Error Handling",
                "rule_ref": "POL-AMZ-ORD-05",
                "text_vi": "Trong trường hợp xảy ra lỗi hiển thị giá rõ ràng do sự cố kỹ thuật, hệ thống có quyền hủy đơn hàng trước khi giao và hoàn lại đầy đủ tiền, đồng thời thông báo giải thích chi tiết cho khách hàng.",
                "text_en": "In the event of an obvious technical typographical pricing error on item catalog pages, the marketplace reserves the legal right to cancel the order prior to dispatch with an immediate full refund and formal notification.",
            },
            {
                "clause_id": "AMZ-ORD-WARRANTY",
                "title_vi": "Bảo hành chính hãng sau thời hạn đổi trả 30 ngày",
                "title_en": "Manufacturer Warranty Coverage Post 30-Day Return Window",
                "rule_ref": "POL-AMZ-ORD-06",
                "text_vi": "Sau khi hết hạn mức đổi trả 30 ngày của sàn, sản phẩm gặp sự cố kỹ thuật sẽ được hưởng chế độ bảo hành sửa chữa trực tiếp từ trung tâm bảo hành ủy quyền của nhà sản xuất theo phiếu bảo hành đi kèm.",
                "text_en": "After the initial 30-day return window expires, technical defects are serviced directly under official manufacturer warranty programs through authorized national service centers according to enclosed warranty documentation.",
            },
            {
                "clause_id": "AMZ-ORD-PAYMENT-DECLINE",
                "title_vi": "Thời hạn 24 giờ cập nhật phương thức khi thẻ thanh toán bị từ chối",
                "title_en": "Payment Decline 24-Hour Card Update Grace Window",
                "rule_ref": "POL-AMZ-ORD-07",
                "text_vi": "Nếu thẻ thanh toán của khách bị ngân hàng từ chối ủy quyền khi đơn chuẩn bị xuất kho, đơn hàng sẽ được giữ chỗ trong 24 giờ để khách hàng cập nhật số thẻ mới trước khi hệ thống tự động hủy đơn.",
                "text_en": "If payment authorization fails during dispatch processing, the reservation is preserved for 24 hours allowing the buyer to update payment card details before automatic cancellation takes effect.",
            },
            {
                "clause_id": "AMZ-ORD-QUANTITY-LIMIT",
                "title_vi": "Giới hạn số lượng mua tối đa chống đầu cơ hàng hóa",
                "title_en": "Household Quantity Purchase Limits",
                "rule_ref": "POL-AMZ-ORD-08",
                "text_vi": "Nhằm bảo đảm quyền lợi cho người tiêu dùng cá nhân, sàn áp dụng giới hạn số lượng tối đa cho mỗi hộ gia đình hoặc địa chỉ đối với các mặt hàng giảm giá sâu, sữa bột hoặc linh kiện máy tính.",
                "text_en": "To safeguard retail consumer access and discourage unauthorized commercial hoarding, limits on maximum allowable purchase quantities per household or destination address apply to heavily discounted promotions.",
            },
            {
                "clause_id": "AMZ-ORD-UNAUTHORIZED",
                "title_vi": "Xử lý giao dịch trái phép và bảo vệ an toàn tài khoản",
                "title_en": "Unauthorized Charges and Account Security Escalation",
                "rule_ref": "POL-AMZ-ORD-09",
                "text_vi": "Khách hàng phát hiện các khoản trừ tiền mua sắm không rõ nguồn gốc trên tài khoản cần thông báo ngay lập tức. Sàn sẽ đóng băng đơn hàng đang xử lý và hỗ trợ hoàn lại 100% tiền bị kẻ gian lợi dụng.",
                "text_en": "Customers identifying unauthorized transactions must alert security support immediately. Active in-progress orders are frozen and verified fraudulent charges are reimbursed in full following swift investigation.",
            },
            {
                "clause_id": "AMZ-ORD-COMMUNICATION",
                "title_vi": "Kênh liên lạc chính thức và phòng chống lừa đảo giả mạo",
                "title_en": "Official Verified Communications and Anti-Phishing Safeguards",
                "rule_ref": "POL-AMZ-ORD-10",
                "text_vi": "Hệ thống chỉ gửi thông báo xác nhận đơn hàng qua địa chỉ email chính thức và trung tâm tin nhắn trên ứng dụng. Sàn không bao giờ gọi điện yêu cầu khách hàng cung cấp mật khẩu hoặc mã OTP ngân hàng.",
                "text_en": "Official order correspondence is dispatched exclusively through authenticated email domains and the in-app Message Center. Platform staff never solicit passwords or bank OTP authorization codes over telephone calls.",
            },
        ],
    },
]


def compute_sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def build_corpus():
    print(f"=== BẮT ĐẦU XUẤT BẢN KHO CHÍNH SÁCH {POLICY_VERSION} ===")
    all_clauses = []

    for doc in DOCUMENTS:
        doc_id = doc["doc_id"]
        title_vi = doc["title_vi"]
        title_en = doc["title_en"]

        vi_markdown_lines = [f"# {title_vi}", ""]
        en_markdown_lines = [f"# {title_en}", ""]

        for clause in doc["clauses"]:
            cid = clause["clause_id"]

            clause_record = {
                "document_id": doc_id,
                "clause_id": cid,
                "title_vi": clause["title_vi"],
                "title_en": clause["title_en"],
                "rule_ref": clause["rule_ref"],
                "policy_version": POLICY_VERSION,
                "effective_from": EFFECTIVE_FROM,
                "effective_to": EFFECTIVE_TO,
                "text_vi": clause["text_vi"],
                "text_en": clause["text_en"],
            }
            all_clauses.append(clause_record)

            vi_markdown_lines.extend(
                [
                    f"## {clause['title_vi']} (`{cid}`)",
                    f"**Mã quy tắc đối soát:** `{clause['rule_ref']}`  ",
                    f"**Hiệu lực:** {EFFECTIVE_FROM[:10]} đến {EFFECTIVE_TO[:10]}",
                    "",
                    clause["text_vi"],
                    "",
                ]
            )

            en_markdown_lines.extend(
                [
                    f"## {clause['title_en']} (`{cid}`)",
                    f"**Rule Reference:** `{clause['rule_ref']}`  ",
                    f"**Effective:** {EFFECTIVE_FROM[:10]} to {EFFECTIVE_TO[:10]}",
                    "",
                    clause["text_en"],
                    "",
                ]
            )

        # Ghi các file Markdown theo nhóm tài liệu
        (VI_DIR / f"overview_{doc_id}.md").write_text(
            "\n".join(vi_markdown_lines), encoding="utf-8"
        )
        (EN_DIR / f"overview_{doc_id}.md").write_text(
            "\n".join(en_markdown_lines), encoding="utf-8"
        )

        # Ghi từng điều khoản thành một tệp Markdown độc lập
        for clause in doc["clauses"]:
            cid = clause["clause_id"]
            vi_clause_doc = [
                f"# {clause['title_vi']}",
                "",
                f"**Mã điều khoản (Clause ID):** `{cid}`  ",
                f"**Mã quy tắc (Rule Ref):** `{clause['rule_ref']}`  ",
                f"**Chuyên mục:** {title_vi} (`{doc_id}`)  ",
                f"**Thời gian hiệu lực:** {EFFECTIVE_FROM[:10]} đến {EFFECTIVE_TO[:10]}",
                "",
                "## Nội dung quy định",
                "",
                clause["text_vi"],
            ]
            en_clause_doc = [
                f"# {clause['title_en']}",
                "",
                f"**Clause ID:** `{cid}`  ",
                f"**Rule Reference:** `{clause['rule_ref']}`  ",
                f"**Category:** {title_en} (`{doc_id}`)  ",
                f"**Effective Period:** {EFFECTIVE_FROM[:10]} to {EFFECTIVE_TO[:10]}",
                "",
                "## Official Policy Terms",
                "",
                clause["text_en"],
            ]
            (VI_DIR / f"{cid}.md").write_text(
                "\n".join(vi_clause_doc), encoding="utf-8"
            )
            (EN_DIR / f"{cid}.md").write_text(
                "\n".join(en_clause_doc), encoding="utf-8"
            )

        print(
            f"- Đã xuất bản nhóm '{doc_id}': {len(doc['clauses'])} tệp điều khoản độc lập."
        )

    master_corpus = {
        "policy_version": POLICY_VERSION,
        "generated_at": datetime.now(UTC).isoformat(),
        "total_documents": len(DOCUMENTS),
        "total_clauses": len(all_clauses),
        "clauses": all_clauses,
    }

    corpus_json_path = POLICIES_DIR / "policy_corpus.json"
    with open(corpus_json_path, "w", encoding="utf-8") as f:
        json.dump(master_corpus, f, ensure_ascii=False, indent=2)

    print(f"\n=== HOÀN TẤT XUẤT BẢN KHO CHÍNH SÁCH {POLICY_VERSION} ===")
    print(f"- Tổng số nhóm tài liệu: {len(DOCUMENTS)}")
    print(f"- Tổng số điều khoản (Chunks): {len(all_clauses)} điều khoản song ngữ")
    print(f"- Tệp JSON tổng thể: {corpus_json_path}")
    print(f"- Thư mục văn bản tiếng Việt: {VI_DIR}")
    print(f"- Thư mục văn bản tiếng Anh: {EN_DIR}")


if __name__ == "__main__":
    build_corpus()
