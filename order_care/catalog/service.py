"""Product catalog and customer checkout service."""

import csv
import secrets
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from order_care.auth.guard import PermissionDeniedError, ResourceNotFoundError
from order_care.catalog.schemas import (
    CategoryItem,
    CheckoutInput,
    CheckoutOutput,
    ProductCatalogOutput,
    ProductItem,
)
from order_care.db.models import (
    DatasetRelease,
    Order,
    OrderItem,
    PaymentComponent,
    Principal,
)

ROOT_DIR = Path(__file__).resolve().parents[2]
FIXTURES_DIR = ROOT_DIR / "data" / "fixtures"

CATEGORY_TRANSLATIONS: dict[str, dict[str, str]] = {
    "utilidades_domesticas": {
        "en": "Housewares",
        "vi": "Đồ gia dụng",
        "desc_en": "High quality kitchen and home essentials crafted for daily durability.",
        "desc_vi": "Vật dụng gia đình và đồ dùng nhà bếp cao cấp bền đẹp mỗi ngày.",
    },
    "artigos_de_natal": {
        "en": "Christmas Supplies",
        "vi": "Đồ trang trí Giáng sinh",
        "desc_en": "Festive holiday lights and warm decorative accents for Christmas season.",
        "desc_vi": "Đèn trang trí lễ hội và phụ kiện Giáng sinh ấm cúng cho tổ ấm.",
    },
    "automotivo": {
        "en": "Automotive",
        "vi": "Phụ kiện ô tô",
        "desc_en": "Professional vehicle accessories and road travel maintenance gear.",
        "desc_vi": "Phụ kiện xe hơi chuyên dụng và thiết bị bảo trì hành trình an toàn.",
    },
    "beleza_saude": {
        "en": "Health & Beauty",
        "vi": "Sức khỏe & Sắc đẹp",
        "desc_en": "Organic skincare and personal care formulas for daily wellness.",
        "desc_vi": "Sản phẩm chăm sóc da và sức khỏe cá nhân chiết xuất tự nhiên.",
    },
    "brinquedos": {
        "en": "Toys & Games",
        "vi": "Đồ chơi & Trí tuệ",
        "desc_en": "Educational and creative developmental toys for children of all ages.",
        "desc_vi": "Đồ chơi thông minh phát triển tư duy sáng tạo cho trẻ nhỏ.",
    },
    "cama_mesa_banho": {
        "en": "Bed & Bath",
        "vi": "Chăn ga gối đệm",
        "desc_en": "Breathable 100% natural cotton luxury bedding and towel sets.",
        "desc_vi": "Bộ chăn ga gối cotton lụa cao cấp êm ái cho giấc ngủ trọn vẹn.",
    },
    "climatizacao": {
        "en": "Air Conditioning & Climate",
        "vi": "Điều hòa & Làm mát",
        "desc_en": "Energy efficient home cooling and air circulation devices.",
        "desc_vi": "Thiết bị làm mát và tuần hoàn không khí tiết kiệm điện năng.",
    },
    "consoles_games": {
        "en": "Consoles & Gaming",
        "vi": "Máy chơi game & Phụ kiện",
        "desc_en": "Precision gaming controllers and high-performance interactive peripherals.",
        "desc_vi": "Tay cầm chơi game và phụ kiện tương tác giải trí độ nhạy cao.",
    },
    "cool_stuff": {
        "en": "Cool Tech & Gadgets",
        "vi": "Đồ công nghệ độc đáo",
        "desc_en": "Unique lifestyle gadgets and trending modern lifestyle tech.",
        "desc_vi": "Thiết bị công nghệ độc đáo và phụ kiện phong cách hiện đại.",
    },
    "eletronicos": {
        "en": "Consumer Electronics",
        "vi": "Thiết bị điện tử",
        "desc_en": "Multi-port fast charging hubs and smart power accessories.",
        "desc_vi": "Củ sạc nhanh GaN đa cổng và thiết bị nguồn điện thông minh.",
    },
    "esporte_lazer": {
        "en": "Sports & Outdoors",
        "vi": "Thể thao & Dã ngoại",
        "desc_en": "Durable athletic gear and home workout fitness essentials.",
        "desc_vi": "Dụng cụ thể thao dã ngoại và rèn luyện thể lực bền bỉ tại nhà.",
    },
    "ferramentas_jardim": {
        "en": "Garden Tools",
        "vi": "Dụng cụ làm vườn",
        "desc_en": "Heavy-duty electric garden trimmers and outdoor landscaping tools.",
        "desc_vi": "Dụng cụ làm vườn và máy cắt tỉa cây cảnh sân vườn công suất cao.",
    },
    "informatica_acessorios": {
        "en": "Computers & Peripherals",
        "vi": "Tin học & Phụ kiện",
        "desc_en": "Ergonomic wireless peripherals and high speed computer accessories.",
        "desc_vi": "Bàn phím cơ công thái học và phụ kiện máy tính tốc độ cao.",
    },
    "livros_interesse_geral": {
        "en": "General Books",
        "vi": "Sách kiến thức & Đời sống",
        "desc_en": "Bestselling literature and science thinking paperbacks.",
        "desc_vi": "Sách khoa học thường thức và phát triển tư duy chọn lọc.",
    },
    "moveis_decoracao": {
        "en": "Home Decor & Furniture",
        "vi": "Nội thất & Trang trí",
        "desc_en": "Scandinavian minimalist floor lamps and living room styling.",
        "desc_vi": "Đèn sàn và phụ kiện trang trí nội thất phong cách Bắc Âu hiện đại.",
    },
    "moveis_escritorio": {
        "en": "Office Furniture",
        "vi": "Nội thất văn phòng",
        "desc_en": "Ergonomic mesh chairs designed for spine support and long work hours.",
        "desc_vi": "Ghế xoay văn phòng lưới công thái học bảo vệ cột sống tối đa.",
    },
    "perfumaria": {
        "en": "Perfumery & Fragrance",
        "vi": "Nước hoa cao cấp",
        "desc_en": "Long-lasting luxury fragrance crafted with botanical notes.",
        "desc_vi": "Nước hoa lưu hương lâu với tinh chất thảo mộc thiên nhiên.",
    },
    "pet_shop": {
        "en": "Pet Supplies",
        "vi": "Đồ dùng thú cưng",
        "desc_en": "Orthopedic washable pet beds and cozy resting comfort.",
        "desc_vi": "Đệm nằm êm ái chống thấm nước cho chó mèo cưng.",
    },
    "telefonia": {
        "en": "Telephony & Audio",
        "vi": "Điện thoại & Âm thanh",
        "desc_en": "Crystal-clear wireless audio and Bluetooth mobile accessories.",
        "desc_vi": "Tai nghe không dây chống ồn và phụ kiện di động chính hãng.",
    },
}

PRODUCT_TITLES: dict[str, dict[str, str]] = {
    "01bacce2c74317ed2524bcaabae2e9d4": {
        "vi": "Bộ hộp bảo quản thực phẩm chân không Eco",
        "en": "Eco Vacuum Food Storage Container Set",
        "badge": "Phổ biến",
    },
    "1522589c64efd46731d3522568e5bc83": {
        "vi": "Dây đèn LED trang trí Giáng sinh 10m ánh sáng ấm",
        "en": "Warm LED Christmas Holiday Fairy Lights 10m",
        "badge": "Mùa lễ hội",
    },
    "2eb384017334e47db9ccf364216799df": {
        "vi": "Nồi áp suất đa năng dung tích 5L chống dính",
        "en": "Multi-Function 5L Non-Stick Pressure Cooker",
        "badge": "Bán chạy",
    },
    "4244733e06e7ecb4970a6e2683c13e61": {
        "vi": "Loa Bluetooth Retro cổ điển vỏ gỗ Vintage",
        "en": "Vintage Wood Grain Portable Bluetooth Speaker",
        "badge": "Yêu thích",
    },
    "4c1e109ecdf58453de365d217cefa64c": {
        "vi": "Nệm thú cưng chống thấm nước cỡ lớn",
        "en": "Waterproof Orthopedic Large Pet Bed",
        "badge": "Đề xuất",
    },
    "557d850972a7d6f792fd18ae1400d9b6": {
        "vi": "Máy cắt cỏ sân vườn chạy điện công suất lớn",
        "en": "Heavy-Duty Electric Lawn Mower & Trimmer",
        "badge": "Cao cấp",
    },
    "59089e1668cc247d055ca3f9149093fc": {
        "vi": "Quạt điều hòa tạo ẩm làm mát không khí tuần hoàn",
        "en": "Evaporative Air Cooling Humidifying Circulator Fan",
        "badge": "Tiết kiệm điện",
    },
    "5a6b04657a4c5ee34285d1e4619a96b4": {
        "vi": "Serum phục hồi và cấp ẩm chuyên sâu Vitamin C",
        "en": "Vitamin C Intensive Hydrating Face Serum",
        "badge": "Chăm sóc da",
    },
    "5f8c74f4a3d2b616857fcb7d4dd1f61a": {
        "vi": "Tuyển tập sách tư duy khoa học và công nghệ hiện đại",
        "en": "Modern Science & Critical Thinking Book Collection",
        "badge": "Sách hay",
    },
    "66f09a6de4f2ef63aaf5349b60a0e0c0": {
        "vi": "Bơm lốp ô tô mini tự động ngắt cảm ứng kỹ thuật số",
        "en": "Digital Auto-Stop Mini Portable Tire Inflator",
        "badge": "Tiện ích xe",
    },
    "7535f3518e1009b17aa6e3fa553e82bc": {
        "vi": "Bộ xếp hình mô hình lâu đài trí tuệ 500 mảnh",
        "en": "500-Piece STEM Creative Castle Building Set",
        "badge": "Cho trẻ em",
    },
    "7634da152a4610f1595efa32f14722fc": {
        "vi": "Nước hoa hương hoa oải hương và gỗ tuyết tùng 50ml",
        "en": "Lavender & Cedarwood Botanical Eau de Parfum 50ml",
        "badge": "Hương thơm dịu",
    },
    "76d75f398634bf194ba99d7297e7d1fa": {
        "vi": "Bàn phím cơ không dây kết nối 3 chế độ RGB",
        "en": "Tri-Mode Wireless RGB Mechanical Keyboard",
        "badge": "Gaming / Văn phòng",
    },
    "816c0585d491ed8127cebbb3dc7c89cf": {
        "vi": "Đường đua xe đồ chơi siêu tốc mô hình cao cấp",
        "en": "High-Speed Die-Cast Toy Race Track Playset",
        "badge": "Quà tặng",
    },
    "82fd0e5d33b58ad696f75449679c1470": {
        "vi": "Máy massage cầm tay trị liệu giảm đau cơ đa năng",
        "en": "Deep Tissue Handheld Percussion Therapy Massager",
        "badge": "Chăm sóc sức khỏe",
    },
    "8d4f2bb7e93e6710a28f34fa83ee7d28": {
        "vi": "Tai nghe Bluetooth chống ồn đàm thoại HD",
        "en": "HD Voice Noise Reduction Bluetooth Earpiece",
        "badge": "Đàm thoại rõ",
    },
    "8d9468efb665050bd137607b0c8ce680": {
        "vi": "Chảo chống dính đá hoa cương tráng men cao cấp 28cm",
        "en": "Granite Coated Non-Stick 28cm Frying Pan",
        "badge": "Bền bỉ",
    },
    "9eae06d51aaa383b2bed5547a19d581c": {
        "vi": "Bộ drap giường cotton Satin 4 món màu xám khói",
        "en": "Smoke Grey Satin Cotton 4-Piece Bedding Set",
        "badge": "Êm ái",
    },
    "a0265e3673ba47db572b54978126f6ae": {
        "vi": "Bàn làm việc thông minh nâng hạ điện tử công thái học",
        "en": "Electric Height Adjustable Ergonomic Standing Desk",
        "badge": "Văn phòng cao cấp",
    },
    "a0eccc912d428eaddf1ef4fe47593ece": {
        "vi": "Ghế văn phòng công thái học tựa lưng đôi đỡ thắt lưng",
        "en": "Dual-Back Lumbar Support Ergonomic Office Chair",
        "badge": "Chống mỏi lưng",
    },
    "a28d469a29d93b4ec13ce26150184e34": {
        "vi": "Tay cầm chơi game không dây Dual Vibration cảm biến",
        "en": "Wireless Dual-Shock Gyroscope Game Controller",
        "badge": "Chơi game đỉnh",
    },
    "a87567bdce60de6f901e3d7c6d8df820": {
        "vi": "Gối nằm cao su non định hình cổ vai gáy",
        "en": "Contoured Memory Foam Cervical Orthopedic Pillow",
        "badge": "Bảo vệ giấc ngủ",
    },
    "ac6c3623068f30de03045865e4e10089": {
        "vi": "Bộ kìm tỉa cành và dụng cụ làm vườn thép không gỉ",
        "en": "Stainless Steel Garden Bypass Pruning Shears Kit",
        "badge": "Thép cao cấp",
    },
    "b000447e24e31a4d7e628ca4d0622131": {
        "vi": "Ốp lưng điện thoại chống sốc kèm giá đỡ xoay 360",
        "en": "Shockproof Phone Protective Case with 360 Ring Stand",
        "badge": "Bảo vệ toàn diện",
    },
    "b59b5899ecf4bcc294a72fdd48adaa94": {
        "vi": "Đế sạc không dây nam châm MagSafe sạc nhanh 15W",
        "en": "15W Fast Magnetic Wireless Charger Charging Pad",
        "badge": "Sạc nhanh",
    },
    "bb1fe952bdc16ef8974d4ca11aec19b7": {
        "vi": "Kem dưỡng chống lão hóa tế bào gốc ban đêm 50g",
        "en": "Overnight Regenerating Anti-Aging Night Cream 50g",
        "badge": "Trẻ hóa làn da",
    },
    "bcac2cdcd851929a5caa3e1508d5abc9": {
        "vi": "Bộ dao làm bếp Đức 6 món nguyên khối sắc bén",
        "en": "German Style 6-Piece Precision Forged Chef Knife Set",
        "badge": "Đầu bếp khuyên dùng",
    },
    "c4a1c4638fa9e2e4861d141d6e0259e7": {
        "vi": "Kệ gia vị xoay thông minh tiết kiệm diện tích",
        "en": "360 Rotating Multi-Tier Kitchen Spice Organizer",
        "badge": "Gọn gàng",
    },
    "c777355d18b72b67abbeef9df44fd0fd": {
        "vi": "Đèn cây đứng trang trí phong cách Bắc Âu Scandinavian",
        "en": "Scandinavian Minimalist Dimmable Living Room Floor Lamp",
        "badge": "Nội thất sang",
    },
    "c8e7c2ef329fcda4a233e7e2f8bb8b7d": {
        "vi": "Bình giữ nhiệt Inox 304 dung tích 1000ml giữ nóng 24h",
        "en": "Vacuum Insulated Stainless Steel 1000ml Thermal Flask",
        "badge": "Giữ nhiệt tốt",
    },
    "cf18e908cb8600dcd21a719db24c48d8": {
        "vi": "Bộ sạc nhanh 65W GaN 3 cổng Type-C và USB-A",
        "en": "65W GaN Fast Charger Triple Port Foldable Plug",
        "badge": "Nhỏ gọn tiện lợi",
    },
    "cffb05bb50a95e92fc26bbb049cc8fe7": {
        "vi": "Thảm trải sàn dệt sợi ngắn chống trơn trượt phòng khách",
        "en": "Anti-Slip Modern Geometry Area Rug for Living Room",
        "badge": "Êm chân",
    },
    "dcecb611ba878d5d8c7853585b285c12": {
        "vi": "Chuột máy tính không dây công thái học Silent Click",
        "en": "Silent Click Ergonomic Wireless Rechargeable Mouse",
        "badge": "Làm việc yên tĩnh",
    },
    "e5f2d52b802189ee658865ca93d83a8f": {
        "vi": "Máy cho thú cưng ăn tự động có camera giám sát thông minh",
        "en": "Smart Pet Feeder with HD Camera & Scheduled Dispenser",
        "badge": "Công nghệ chăm thú",
    },
    "e951fa511351528e83ebde739f059348": {
        "vi": "Hệ thống vòi tưới cây tự động hẹn giờ thông minh",
        "en": "Automatic Drip Irrigation Garden Watering Timer System",
        "badge": "Tiết kiệm nước",
    },
    "ed08ea04c92f5f434c2362f7310fb328": {
        "vi": "Khăn lau nhà bếp đa năng siêu thấm hút sợi Microfiber",
        "en": "Microfiber Ultra-Absorbent Multi-Use Cleaning Cloths",
        "badge": "Tiết kiệm",
    },
    "ef92defde845ab8450f9d70c526ef70f": {
        "vi": "Dụng cụ xay tỏi ớt kéo tay tiện lợi lưỡi dao thép",
        "en": "Manual Pull String Food Chopper & Garlic Mincer",
        "badge": "Dễ sử dụng",
    },
    "f699b297070aa38aaf3de9639302506a": {
        "vi": "Thảm tập Yoga định tuyến chống trơn TPE cao cấp 6mm",
        "en": "Non-Slip Alignment 6mm Eco-Friendly TPE Yoga Mat",
        "badge": "Tập luyện thể thao",
    },
    "f77dd338d9f75229a09cbb9a18fd0c9a": {
        "vi": "Bộ khăn tắm cotton Ai Cập mềm mịn thấm hút nước",
        "en": "Luxury Egyptian Cotton Quick-Dry Bath Towel Set",
        "badge": "Thấm hút tốt",
    },
    "f921da19d229dad9bf3a94e86e7f7f32": {
        "vi": "Bộ xoong nồi inox 5 đáy dùng cho mọi loại bếp",
        "en": "5-Ply Stainless Steel Cookware Saucepan Pot Set",
        "badge": "Bếp từ / Gas",
    },
}


class CatalogService:
    def __init__(self):
        self._products: list[ProductItem] = []
        self._categories: list[CategoryItem] = []
        self._products_by_id: dict[str, ProductItem] = {}
        self._load_fixtures()

    def _load_fixtures(self):
        # 1. Load price and freight mapping from order_items.csv
        prices: dict[str, tuple[int, int]] = {}
        order_items_file = FIXTURES_DIR / "order_items.csv"
        if order_items_file.exists():
            with open(order_items_file, "r", encoding="utf-8") as f:
                reader = csv.DictReader(f)
                for row in reader:
                    pid = row["product_id"]
                    if pid not in prices:
                        prices[pid] = (
                            int(row["price_centavos"]),
                            int(row["freight_value_centavos"]),
                        )

        # 2. Load categories count and names
        cat_counts: dict[str, int] = {}
        products_file = FIXTURES_DIR / "products.csv"
        raw_products: list[dict[str, Any]] = []
        if products_file.exists():
            with open(products_file, "r", encoding="utf-8") as f:
                reader = csv.DictReader(f)
                for row in reader:
                    raw_products.append(row)
                    c = row["product_category_name"]
                    cat_counts[c] = cat_counts.get(c, 0) + 1

        # 3. Build product items
        item_list: list[ProductItem] = []
        for i, row in enumerate(raw_products):
            pid = row["product_id"]
            cat = row["product_category_name"]
            price_cent, freight_cent = prices.get(pid, (4990, 1500))

            cat_info = CATEGORY_TRANSLATIONS.get(
                cat,
                {
                    "en": cat.replace("_", " ").title(),
                    "vi": cat.replace("_", " ").title(),
                    "desc_en": "High quality product.",
                    "desc_vi": "Sản phẩm chất lượng cao.",
                },
            )

            title_info = PRODUCT_TITLES.get(
                pid,
                {
                    "vi": f"{cat_info['vi']} mã {pid[:6]}",
                    "en": f"{cat_info['en']} item {pid[:6]}",
                    "badge": None,
                },
            )

            # Pseudo-deterministic rating from hash
            rating_val = 4.5 + (hash(pid) % 5) * 0.1
            rating = round(min(5.0, rating_val), 1)
            review_count = 12 + (abs(hash(pid)) % 88)

            item = ProductItem(
                product_id=pid,
                category=cat,
                category_name_vi=cat_info["vi"],
                category_name_en=cat_info["en"],
                name_vi=title_info["vi"],
                name_en=title_info["en"],
                description_vi=cat_info["desc_vi"],
                description_en=cat_info["desc_en"],
                price_centavos=price_cent,
                price_brl=f"{price_cent / 100:.2f}",
                freight_centavos=freight_cent,
                freight_brl=f"{freight_cent / 100:.2f}",
                weight_g=int(row.get("product_weight_g") or 1000),
                length_cm=int(row.get("product_length_cm") or 30),
                height_cm=int(row.get("product_height_cm") or 20),
                width_cm=int(row.get("product_width_cm") or 20),
                photos_qty=int(row.get("product_photos_qty") or 1),
                rating=rating,
                review_count=review_count,
                badge=title_info.get("badge"),
            )
            item_list.append(item)
            self._products_by_id[pid] = item

        self._products = item_list

        # Build categories list
        cat_list: list[CategoryItem] = []
        for cat_id, cnt in sorted(cat_counts.items(), key=lambda x: -x[1]):
            tr = CATEGORY_TRANSLATIONS.get(
                cat_id,
                {
                    "en": cat_id.replace("_", " ").title(),
                    "vi": cat_id.replace("_", " ").title(),
                },
            )
            cat_list.append(
                CategoryItem(
                    id=cat_id,
                    name_vi=tr["vi"],
                    name_en=tr["en"],
                    count=cnt,
                )
            )
        self._categories = cat_list

    def get_catalog(
        self,
        category: str | None = None,
        search: str | None = None,
        sort_by: str | None = None,
    ) -> ProductCatalogOutput:
        results = self._products

        if category and category.lower() != "all":
            c_low = category.lower().strip()
            results = [p for p in results if p.category.lower() == c_low]

        if search and search.strip():
            s_low = search.lower().strip()
            results = [
                p
                for p in results
                if s_low in p.name_vi.lower()
                or s_low in p.name_en.lower()
                or s_low in p.category_name_vi.lower()
                or s_low in p.category_name_en.lower()
                or s_low in p.product_id.lower()
            ]

        if sort_by == "price_asc":
            results = sorted(results, key=lambda x: x.price_centavos)
        elif sort_by == "price_desc":
            results = sorted(results, key=lambda x: -x.price_centavos)
        elif sort_by == "rating":
            results = sorted(results, key=lambda x: -x.rating)

        return ProductCatalogOutput(
            products=results,
            categories=self._categories,
            total=len(results),
        )

    def get_product(self, product_id: str) -> ProductItem | None:
        return self._products_by_id.get(product_id)

    async def checkout(
        self,
        session: AsyncSession,
        principal: Principal,
        payload: CheckoutInput,
    ) -> CheckoutOutput:
        """Thực hiện đặt hàng mới cho khách hàng với kiểm toán tiền chuẩn centavos."""
        if principal.role != "customer":
            raise PermissionDeniedError(
                "Chỉ khách hàng mới có thể tạo đơn hàng mua sắm."
            )

        customer_id = principal.customer_id_mapping or principal.principal_id
        order_id = f"ord_shop_{secrets.token_hex(6)}"

        now = datetime.now(UTC)
        purchase_time_str = now.strftime("%Y-%m-%d %H:%M:%S")
        approved_time_str = purchase_time_str
        estimated_delivery_str = (now + timedelta(days=14)).strftime(
            "%Y-%m-%d %H:%M:%S"
        )

        active_rel = await session.scalar(select(DatasetRelease.release_id).limit(1))
        if not active_rel:
            default_release = DatasetRelease(
                release_id="production_v1",
                dataset_name="Production Orders",
                version="1.0.0",
                license="proprietary",
                manifest_sha256="0" * 64,
                report_json="{}",
            )
            session.add(default_release)
            await session.flush()
            active_rel = default_release.release_id

        # Create base order
        order = Order(
            order_id=order_id,
            customer_id=customer_id,
            order_status="processing",
            order_purchase_timestamp=purchase_time_str,
            order_approved_at=approved_time_str,
            order_delivered_carrier_date=None,
            order_delivered_customer_date=None,
            order_estimated_delivery_date=estimated_delivery_str,
            is_scenario_override=False,
            source_type="synthetic",
            dataset_release_id=active_rel,
        )
        session.add(order)
        await session.flush()

        # Build order items and tally money
        total_items_centavos = 0
        total_freight_centavos = 0
        item_seq = 1

        for item_in in payload.items:
            product = self.get_product(item_in.product_id)
            if not product:
                raise ResourceNotFoundError(
                    f"Sản phẩm không tồn tại: {item_in.product_id}"
                )

            for _ in range(item_in.quantity):
                order_item = OrderItem(
                    order_id=order_id,
                    order_item_id=item_seq,
                    product_id=product.product_id,
                    seller_id="seller_olist_official",
                    price_centavos=product.price_centavos,
                    freight_value_centavos=product.freight_centavos,
                )
                session.add(order_item)
                total_items_centavos += product.price_centavos
                total_freight_centavos += product.freight_centavos
                item_seq += 1

        total_order_centavos = total_items_centavos + total_freight_centavos

        # Create payment record
        payment = PaymentComponent(
            order_id=order_id,
            payment_sequential=1,
            payment_type=payload.payment_type,
            payment_installments=1,
            payment_value_centavos=total_order_centavos,
        )
        session.add(payment)
        await session.flush()

        return CheckoutOutput(
            order_id=order_id,
            order_status="processing",
            items_count=item_seq - 1,
            items_total_centavos=total_items_centavos,
            freight_total_centavos=total_freight_centavos,
            order_total_centavos=total_order_centavos,
            order_total_brl=f"{total_order_centavos / 100:.2f}",
            estimated_delivery_date=estimated_delivery_str,
            purchase_timestamp=purchase_time_str,
            source_type="synthetic",
        )


catalog_service = CatalogService()
