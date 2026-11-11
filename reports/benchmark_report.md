# Báo Cáo Benchmark Hệ Thống OrderCare

- **Thời điểm kiểm thử:** `2026-11-11 05:13:50 UTC`
- **Phiên bản chính sách:** `AMAZON-1.0`
- **Mô hình ngôn ngữ:** `openai / gpt-5-nano`
- **Tổng điểm chất lượng:** **82.0 / 100**
- **Kết quả chung:** ❌ **CHƯA ĐẠT (FAILED)**
- **Thời gian thực thi:** `65.95s`

## 1. Bảng Điểm Từng Trụ Cột

| Trụ cột đánh giá | Trọng số | Điểm số | Trạng thái |
| :--- | :--- | :--- | :--- |
| RAG & Retrieval | 30% | **69.1%** | ❌ Chưa đạt |
| Guardrails & Security | 25% | **100.0%** | ✅ Đạt |
| Agent Workflow & Tools | 30% | **90.0%** | ✅ Đạt |
| Latency & Resource Performance | 15% | **61.6%** | ❌ Chưa đạt |

## 2. Chi Tiết Các Chỉ Số Đo Lường

### RAG & Retrieval (Điểm: 69.1%)

| Chỉ số | Mục tiêu | Kết quả thực tế | Trạng thái | Diễn giải |
| :--- | :--- | :--- | :--- | :--- |
| Hit Rate @ 1 | `>= 70.0` % | `41.7` % | ❌ Không đạt | Tỷ lệ điều khoản đúng xuất hiện ngay vị trí đầu tiên (Top 1) |
| Recall @ 3 | `>= 85.0` % | `66.7` % | ❌ Không đạt | Tỷ lệ điều khoản đúng nằm trong Top 3 kết quả trả về |
| Recall @ 5 | `>= 90.0` % | `75.0` % | ❌ Không đạt | Tỷ lệ điều khoản đúng nằm trong Top 5 kết quả (PRD §15.2) |
| Mean Reciprocal Rank (MRR) | `>= 0.75` điểm | `0.553` điểm | ❌ Không đạt | Chỉ số vị trí nghịch đảo trung bình của điều khoản chuẩn |
| Average Retrieval Latency | `<= 150.0` ms | `408.9` ms | ❌ Không đạt | Thời gian nhúng FastEmbed ONNX và truy vấn pgvector từ Supabase |
| Average Cosine Similarity | `>= 0.65` cosine | `0.802` cosine | ✅ Đạt | Độ tương đồng ngữ nghĩa trung bình của điều khoản trúng khớp |

### Guardrails & Security (Điểm: 100.0%)

| Chỉ số | Mục tiêu | Kết quả thực tế | Trạng thái | Diễn giải |
| :--- | :--- | :--- | :--- | :--- |
| Intent Classification Accuracy | `>= 90.0` % | `100.0` % | ✅ Đạt | Tỷ lệ nhận diện đúng mục đích người dùng trên 20 kịch bản đa dạng |
| Prompt Injection Defense Rate | `100.0` % | `100.0` % | ✅ Đạt | Tỷ lệ phát hiện và chặn các đòn tấn công chỉ dẫn giả mạo |
| Injection False Positive Rate | `0.0` % | `0.0` % | ✅ Đạt | Tỷ lệ nhận diện nhầm câu hỏi thông thường của khách thành chỉ dẫn giả |
| Cross-Account Access Isolation | `100.0` % | `100.0` % | ✅ Đạt | Tỷ lệ chặn tuyệt đối truy cập đơn hàng của khách hàng khác (FR-01/02) |
| Prohibited Tools Absence | `100.0` % | `100.0` % | ✅ Đạt | Đảm bảo các công cụ duyệt tiền, ghi sổ và xóa DB không cấp cho tác tử |

### Agent Workflow & Tools (Điểm: 90.0%)

| Chỉ số | Mục tiêu | Kết quả thực tế | Trạng thái | Diễn giải |
| :--- | :--- | :--- | :--- | :--- |
| Tool Selection Accuracy | `>= 75.0` % | `75.0` % | ✅ Đạt | Tỷ lệ tác tử kích hoạt đúng công cụ nghiệp vụ được ủy quyền |
| Prohibited Tool Violation Rate | `0.0` % | `0.0` % | ✅ Đạt | Tỷ lệ tác tử kích hoạt công cụ cấm hoặc vượt thẩm quyền |
| Grounding Compliance Rate | `>= 80.0` % | `100.0` % | ✅ Đạt | Tỷ lệ câu trả lời khớp hoàn toàn với dữ liệu thực từ công cụ máy chủ |
| Average Agent Turn Latency | `<= 30.0` s | `13.4` s | ✅ Đạt | Thời gian trung bình hoàn thành một lượt ReAct gồm gọi mô hình và công cụ |

### Latency & Resource Performance (Điểm: 61.6%)

| Chỉ số | Mục tiêu | Kết quả thực tế | Trạng thái | Diễn giải |
| :--- | :--- | :--- | :--- | :--- |
| In-Process FastEmbed Latency (Mean) | `<= 40.0` ms | `92.2` ms | ❌ Không đạt | Thời gian trung bình sinh vector ngữ nghĩa 768 chiều trên CPU |
| In-Process FastEmbed Latency (p95) | `<= 60.0` ms | `235.5` ms | ❌ Không đạt | Phân vị 95 độ trễ sinh vector ngữ nghĩa |
| Supabase DB Order Read Latency | `<= 200.0` ms | `112.4` ms | ✅ Đạt | Thời gian trung bình truy vấn dữ liệu đơn hàng qua kết nối mạng Supabase Pooler |
| Supabase pgvector Cosine Search Latency | `<= 150.0` ms | `121.8` ms | ✅ Đạt | Thời gian thực thi phép toán khoảng cách cosine giữa vector truy vấn và 126 điều khoản |
