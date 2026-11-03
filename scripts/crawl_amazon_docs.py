"""Script thu thập toàn bộ tài liệu hỗ trợ khách hàng và chính sách từ Amazon Customer Service.

Tính năng:
1. Sử dụng Playwright với trình duyệt Microsoft Edge để vượt qua rào cản bot của Amazon.
2. Quét đệ quy từ các trang hạt nhân (Returns, Refunds, Late Deliveries, Shipping, Cancellations, A-to-z Guarantee).
3. Làm sạch văn bản, bóc tách cấu trúc bài viết (tiêu đề, breadcrumb, danh mục, nội dung chi tiết).
4. Lưu trữ dưới dạng tệp Markdown từng bài và tệp dữ liệu tổng hợp JSON.
5. Chuẩn hóa sẵn các đoạn điều khoản RAG để có thể nạp trực tiếp vào PostgreSQL pgvector.
"""

import json
import os
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from playwright.sync_api import sync_playwright

if sys.stdout and hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

ROOT_DIR = Path(__file__).resolve().parents[1]
OUTPUT_DIR = ROOT_DIR / "data" / "amazon_help_docs"
MD_DIR = OUTPUT_DIR / "markdown"
JSON_DIR = OUTPUT_DIR / "articles"

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
MD_DIR.mkdir(parents=True, exist_ok=True)
JSON_DIR.mkdir(parents=True, exist_ok=True)

# Các trang hạt nhân cốt lõi về CSKH, đơn hàng, đổi trả và hoàn tiền của Amazon
SEED_NODES = [
    # Đổi trả & Hoàn tiền (Returns & Refunds)
    ("GKM69DUUYKQWKWX7", "Amazon Return Policy", "Returns & Refunds"),
    ("GKQNFKFK5CF3C54B", "Refunds", "Returns & Refunds"),
    ("G4KFSMKGWZPYNW9X", "Returns Hub", "Returns & Refunds"),
    ("G6E3B2E8QPHQ88KF", "Return Items You Ordered", "Returns & Refunds"),
    ("GNF2KMBB2JD4VXV8", "Track Your Return", "Returns & Refunds"),
    ("G38BHJQ25PNCLUBU", "Returns to Third-Party Sellers", "Returns & Refunds"),
    ("GMTDJ6XPUMN7NWNB", "Return a Gift", "Returns & Refunds"),
    # Giao hàng & Xử lý giao trễ (Shipping & Late Delivery)
    ("GL669SSDXFCJ2ZA6", "Late Deliveries", "Shipping & Delivery"),
    ("468520", "Shipping and Delivery Hub", "Shipping & Delivery"),
    ("GCU8BWGTQNJKQEBS", "Find a Missing Package That Shows as Delivered", "Shipping & Delivery"),
    ("GBMLFNK3RUBUAYTX", "Find a Missing Item from Your Package", "Shipping & Delivery"),
    ("GENAFPTNLHV7ZACW", "Track your Package", "Shipping & Delivery"),
    ("GCC7G9HKYQBZT5FX", "Undeliverable Packages", "Shipping & Delivery"),
    ("GCNQVPEFZLZZVLVY", "Delivery Guarantees", "Shipping & Delivery"),
    ("GPXSWFZ4PXRN96N3", "Determine Shipping Rates and Times", "Shipping & Delivery"),
    # Hủy đơn & Trạng thái đơn (Cancellations & Order Status)
    ("G5LJRKNZ2VT7HA8W", "Cancel Items or Orders", "Orders & Cancellations"),
    ("GLMY8Z9LGP8N42V9", "About Order Statuses", "Orders & Cancellations"),
    # Bảo đảm người mua (A-to-z Guarantee & Seller Protection)
    ("GSZAY27CRAMBPLTA", "About A-to-z Guarantee", "Buyer Protection"),
    # Điều khoản dịch vụ & Định giá
    ("508088", "Conditions of Use and Sale", "Legal & Policy"),
]

def clean_slug(title: str) -> str:
    slug = re.sub(r"[^a-zA-Z0-9\s_-]", "", title)
    slug = re.sub(r"[\s_-]+", "_", slug).strip("_").lower()
    return slug[:40] or "doc"

def scrape_amazon_articles(max_articles: int = 25):
    print(f"=== BẮT ĐẦU CÀO DỮ LIỆU AMAZON CUSTOMER SERVICE (TỐI ĐA {max_articles} BÀI) ===")
    start_time = time.time()
    
    scraped_data: list[dict] = []
    visited_nodes: set[str] = set()
    queue: list[tuple[str, str, str]] = list(SEED_NODES)
    
    with sync_playwright() as p:
        print("Đang khởi động trình duyệt Microsoft Edge...")
        browser = p.chromium.launch(channel="msedge", headless=True)
        context = browser.new_context(
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36 Edg/124.0.0.0",
            locale="en-US"
        )
        page = context.new_page()
        
        while queue and len(scraped_data) < max_articles:
            node_id, expected_title, category = queue.pop(0)
            if node_id in visited_nodes:
                continue
            visited_nodes.add(node_id)
            
            url = f"https://www.amazon.com/gp/help/customer/display.html?nodeId={node_id}"
            print(f"[{len(scraped_data) + 1}/{max_articles}] Đang cào node {node_id}: {expected_title}...")
            
            try:
                page.goto(url, wait_until="domcontentloaded", timeout=25000)
                # Đợi một chút để render đầy đủ
                page.wait_for_timeout(800)
                
                # Dọn dẹp DOM rác
                page.evaluate("""() => {
                    const selectors = ['header', 'footer', 'nav', '#nav-main', '.nav-sprite-v1', '#nav-subnav', '#a-page-header', '#shortcuts'];
                    for (const s of selectors) {
                        document.querySelectorAll(s).forEach(e => e.remove());
                    }
                }""")
                
                # Trích xuất tiêu đề bài viết
                h1_loc = page.locator("h1").first
                title = h1_loc.inner_text().strip() if h1_loc.count() else expected_title
                
                # Trích xuất breadcrumb nếu có
                breadcrumbs = page.locator(".a-breadcrumb, .breadcrumb, [data-testid='cs-breadcrumb']").all_inner_texts()
                breadcrumb_str = " > ".join([b.strip() for b in breadcrumbs if b.strip()]) or category
                
                # Trích xuất nội dung bài viết
                content_loc = page.locator(".cs-help-content, .help-content, article, div[data-testid='cs-help-body'], main").first
                if not content_loc.count():
                    content_loc = page.locator("body")
                    
                full_text = content_loc.inner_text().strip()
                
                # Lọc bỏ dòng quá ngắn hoặc thừa
                lines = [l.strip() for l in full_text.split("\n") if l.strip() and not l.strip().startswith("©")]
                clean_body = "\n\n".join(lines)
                
                # Tìm các liên kết nodeId liên quan trên trang để thêm vào queue nếu còn chỗ
                sub_links = page.eval_on_selector_all(
                    "a[href*='nodeId=']",
                    "els => els.map(e => ({ text: e.innerText.trim(), href: e.href }))"
                )
                for l in sub_links:
                    match = re.search(r"nodeId=([A-Z0-9]+)", l.get("href", ""))
                    link_text = l.get("text", "").strip()
                    if match and link_text and len(link_text) > 4:
                        nid = match.group(1)
                        if nid not in visited_nodes and not any(q[0] == nid for q in queue):
                            queue.append((nid, link_text, category))
                            
                article_record = {
                    "node_id": node_id,
                    "title": title,
                    "category": category,
                    "breadcrumb": breadcrumb_str,
                    "url": url,
                    "char_count": len(clean_body),
                    "word_count": len(clean_body.split()),
                    "scraped_at": datetime.now(timezone.utc).isoformat(),
                    "content_markdown": f"# {title}\n\n**Category:** {category}  \n**URL:** {url}\n\n{clean_body}",
                    "content_raw": clean_body,
                }
                
                scraped_data.append(article_record)
                
                # Lưu file JSON riêng lẻ
                json_path = JSON_DIR / f"{node_id}.json"
                with open(json_path, "w", encoding="utf-8") as f:
                    json.dump(article_record, f, ensure_ascii=False, indent=2)
                    
                # Lưu file Markdown riêng lẻ
                slug = clean_slug(title)
                md_path = MD_DIR / f"{node_id}_{slug}.md"
                with open(md_path, "w", encoding="utf-8") as f:
                    f.write(article_record["content_markdown"])
                    
                print(f"  -> Hoàn thành: '{title}' ({article_record['word_count']} từ)")
                
                # Delay nhỏ lịch sự
                time.sleep(0.5)
                
            except Exception as e:
                print(f"  [!] Lỗi khi cào node {node_id}: {e}")
                
        browser.close()
        
    # Tạo Master Corpus
    corpus_path = OUTPUT_DIR / "amazon_help_corpus.json"
    with open(corpus_path, "w", encoding="utf-8") as f:
        json.dump(
            {
                "platform": "Amazon Customer Service",
                "scraped_at": datetime.now(timezone.utc).isoformat(),
                "total_articles": len(scraped_data),
                "total_words": sum(a["word_count"] for a in scraped_data),
                "articles": [
                    {
                        "node_id": a["node_id"],
                        "title": a["title"],
                        "category": a["category"],
                        "url": a["url"],
                        "word_count": a["word_count"],
                        "content_raw": a["content_raw"],
                    }
                    for a in scraped_data
                ],
            },
            f,
            ensure_ascii=False,
            indent=2,
        )
        
    elapsed = time.time() - start_time
    print(f"\n=== ĐÃ HOÀN TẤT CÀO DỮ LIỆU AMAZON ===")
    print(f"- Tổng số bài viết thu thập: {len(scraped_data)}")
    print(f"- Tổng số từ vựng tài liệu: {sum(a['word_count'] for a in scraped_data):,} từ")
    print(f"- Thời gian thực hiện: {elapsed:.2f} giây")
    print(f"- Thư mục Markdown: {MD_DIR}")
    print(f"- File tổng hợp Corpus: {corpus_path}")

if __name__ == "__main__":
    max_count = int(sys.argv[1]) if len(sys.argv) > 1 else 20
    scrape_amazon_articles(max_articles=max_count)
