---
title: XiaoZhi Vietnam MCP Hub
emoji: 🤖
colorFrom: blue
colorTo: indigo
sdk: docker
app_port: 7860
pinned: false
---

# 🤖 XiaoZhi Vietnam MCP Hub (Phí duy trì 0đ/tháng)

Cổng **Multi-Tenant MCP Bridge + Quản lý Bán hàng AI** dành cho Robot AI **XiaoZhi ESP32-S3** tại Việt Nam.

## Tính năng tích hợp sẵn (10 Công cụ MCP)
1. **`get_gold_price`**: Giá vàng SJC, vàng nhẫn 9999 SJC, DOJI, PNJ hôm nay (theo chỉ & theo lượng).
2. **`get_fuel_price`**: Giá xăng dầu bán lẻ Petrolimex mới nhất (Vùng 1 & Vùng 2).
3. **`get_vn_weather`**: Thời tiết thực tế & dự báo 3 ngày cho 63 tỉnh thành Việt Nam.
4. **`get_exchange_rate`**: Tỷ giá ngoại tệ Vietcombank (USD, EUR, JPY, KRW, GBP...) & giá Bitcoin/ETH.
5. **`get_lunar_calendar`**: Lịch Âm Việt Nam (thuật toán thiên văn Hồ Ngọc Đức), Can Chi, Giờ Hoàng Đạo & đếm ngược Tết Nguyên Đán.
6. **`get_vn_news`**: Điểm tin nóng VnExpress theo 8 chuyên mục.
7. **`get_lottery_result`**: Kết quả Xổ số Kiến thiết 3 miền (XSMB, XSMT, XSMN).
8. **`read_vietnamese_poem`**: Đọc nguyên văn thơ Việt Nam từ Wikisource.
9. **`search_knowledge_vn`**: Tra cứu Wikipedia Tiếng Việt & Google News.
10. **`get_shop_info_and_products`**: Tư vấn bán hàng, bảng giá sản phẩm & ưu đãi riêng của từng chủ Robot (cấu hình trực tiếp trên giao diện Web!).

## Các nền tảng triển khai miễn phí 100% (0đ/tháng)
- **Cách 1 (Khuyên dùng - Mạnh nhất): Hugging Face Spaces (Free Docker: 2 vCPU, 16GB RAM)** — Đẩy trực tiếp bộ mã nguồn này lên một Space kiểu `Docker` trên `huggingface.co/spaces`.
- **Cách 2: Render.com Free Web Service + GitHub Actions Keep-Alive** — Có sẵn `render.yaml` và `.github/workflows/keep-awake.yml` tự động ping mỗi 5 phút để server thức 24/7.

## Biến môi trường tùy chọn (Environment Variables)
- `DEFAULT_MCP_ENDPOINTS`: Danh sách `wss://api.xiaozhi.me/mcp/?token=...` mặc định (cách nhau bằng dấu phẩy).
- `GITHUB_GIST_TOKEN` & `GITHUB_GIST_ID`: Tự động đồng bộ sao lưu toàn bộ khách hàng & bảng giá Shop lên GitHub Gist miễn phí (không bao giờ mất dữ liệu khi container miễn phí khởi động lại).
