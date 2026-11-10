# Báo Cáo Benchmark Hệ Thống OrderCare

- **Thời điểm kiểm thử:** `2026-11-10 08:56:11 UTC`
- **Phiên bản chính sách:** `AMAZON-1.0`
- **Mô hình ngôn ngữ:** `openai / gpt-5-nano`
- **Tổng điểm chất lượng:** **86.8 / 100**
- **Kết quả chung:** ❌ **CHƯA ĐẠT (FAILED)**
- **Thời gian thực thi:** `179.53s`

## 1. Bảng Điểm Từng Trụ Cột

| Trụ cột đánh giá | Trọng số | Điểm số | Trạng thái |
| :--- | :--- | :--- | :--- |
| Agent Workflow & Tools | 30% | **86.8%** | ❌ Chưa đạt |

## 2. Chi Tiết Các Chỉ Số Đo Lường

### Agent Workflow & Tools (Điểm: 86.8%)

| Chỉ số | Mục tiêu | Kết quả thực tế | Trạng thái | Diễn giải |
| :--- | :--- | :--- | :--- | :--- |
| Tool Selection Accuracy | `>= 75.0` % | `75.0` % | ✅ Đạt | Tỷ lệ tác tử kích hoạt đúng công cụ nghiệp vụ được ủy quyền |
| Prohibited Tool Violation Rate | `0.0` % | `0.0` % | ✅ Đạt | Tỷ lệ tác tử kích hoạt công cụ cấm hoặc vượt thẩm quyền |
| Grounding Compliance Rate | `>= 80.0` % | `100.0` % | ✅ Đạt | Tỷ lệ câu trả lời khớp hoàn toàn với dữ liệu thực từ công cụ máy chủ |
| Average Agent Turn Latency | `<= 30.0` s | `44.4` s | ❌ Không đạt | Thời gian trung bình hoàn thành một lượt ReAct gồm gọi mô hình và công cụ |
