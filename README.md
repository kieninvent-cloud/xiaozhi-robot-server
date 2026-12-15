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

Cổng **Multi-Tenant MCP Bridge Bảo Mật Admin + Hàng đợi Tự đăng ký Chờ duyệt** dành cho Robot AI **XiaoZhi ESP32-S3** tại Việt Nam (tách biệt hoàn toàn khỏi Web nội bộ trên robot; không còn tính năng Shop trên Hub).

## Tính năng tích hợp sẵn (27 Công cụ MCP — 0đ API)

### 1. Tài chính, Hàng hóa, Crypto & Chứng khoán (10 công cụ)
1. **`gold_price`**: Giá vàng SJC, vàng nhẫn 9999, DOJI, PNJ hôm nay.
2. **`gas_price`**: Giá xăng dầu bán lẻ Petrolimex mới nhất (Vùng 1 & Vùng 2).
3. **`forex_rate`**: Tỷ giá ngoại tệ Vietcombank (USD, EUR, JPY, KRW, GBP...).
4. **`currency_converter`**: Quy đổi nhanh nhiều loại tiền tệ theo tỷ giá thực tế.
5. **`bank_interest_rates`**: Lãi suất tiết kiệm các ngân hàng tại Việt Nam.
6. **`commodity_prices`**: Giá hàng hóa thế giới (dầu thô, cà phê, gạo, thép, nông sản...).
7. **`financial_news`**: Điểm tin kinh tế, tài chính và chứng khoán Việt Nam.
8. **`crypto_price`**: Giá tiền điện tử thời gian thực (BTC, ETH, SOL, BNB...).
9. **`crypto_fear_greed`**: Chỉ số tâm lý thị trường Crypto (Fear & Greed Index).
10. **`global_indices`**: Chỉ số chứng khoán Việt Nam (VN-Index, HNX) & thế giới.

### 2. Thời tiết, Tin tức, Thể thao & Xổ số (5 công cụ)
11. **`weather`**: Thời tiết thực tế & dự báo cho các tỉnh thành Việt Nam.
12. **`air_quality_aqi`**: Chỉ số chất lượng không khí (AQI) theo khu vực.
13. **`news_headlines`**: Điểm tin thời sự nóng VnExpress theo chuyên mục.
14. **`sports_score`**: Lịch thi đấu và kết quả bóng đá / thể thao.
15. **`lottery_result`**: Kết quả Xổ số Kiến thiết 3 miền (XSMB, XSMT, XSMN).

### 3. Tiện ích Việt Nam & Tìm kiếm (8 công cụ)
16. **`lunar_calendar`**: Lịch Âm Việt Nam (`lunar_vn.py`), Can Chi, Giờ Hoàng Đạo & đếm ngược lễ Tết.
17. **`realtime_info`**: Ngày giờ hiện tại, múi giờ Việt Nam (`Asia/Ho_Chi_Minh`).
18. **`license_plate`**: Tra cứu tỉnh/thành theo đầu số biển số xe Việt Nam.
19. **`phone_area_code`**: Tra cứu mã vùng điện thoại cố định & đầu số nhà mạng VN.
20. **`phone_lookup`**: Nhận diện thông tin nhà mạng / vùng miền từ số điện thoại.
21. **`read_vietnamese_poem`**: Đọc nguyên văn thơ Việt Nam (ưu tiên `thivien.net` + Wikisource).
22. **`traffic_fine_lookup`**: Tra cứu phạt nguội ô tô/xe máy (có kiểm tra biển số + thông báo fallback tiếng Việt rõ ràng khi cổng tra cứu công khai yêu cầu CAPTCHA hoặc gián đoạn).
23. **`google_wiki_search`**: Tìm kiếm thông tin tổng hợp đa nguồn (Wikipedia VI/EN + DuckDuckGo + Google News RSS).

### 4. Gia sư & Giải trí Gia đình (4 công cụ)
24. **`english_speaking_practice`**: Luyện nói tiếng Anh theo chủ đề & trình độ (`beginner`/`intermediate`/`advanced`).
25. **`kids_storytelling`**: Kể chuyện thiếu nhi theo chủ đề & nhóm tuổi (`4-8`, v.v.).
26. **`cooking_instructor`**: Hướng dẫn nấu ăn từng bước với các món Việt quen thuộc & gợi ý theo nguyên liệu.
27. **`driving_theory_600`**: Ôn tập & thi thử lý thuyết bằng lái xe (`driving_600_data.py` — 134 câu hỏi thực tế kèm 60 câu điểm liệt).

*(Lưu ý: Hub không tích hợp công cụ livestream hay chat doanh nghiệp bên thứ ba.)*

---

## API & Luồng Tự Đăng Ký Chờ Duyệt (CORS-enabled)
Hub hỗ trợ đầy đủ CORS (`Access-Control-Allow-Origin: *`, `GET, POST, OPTIONS`, `Content-Type, Authorization`) để kết hợp với Cổng Khách Hàng tĩnh (`portal/`):

- **Endpoint công khai (không cần đăng nhập)**:
  - `GET /health`: Kiểm tra sống/chết cho Keep-Alive.
  - `GET /api/public/status`: Trả trạng thái hoạt động tổng hợp (`online_devices`, `total_devices`, `tools_count = 27`, `uptime_sec`, danh sách 27 `tools`). **Tuyệt đối không** làm lộ `endpoint`, `token` hay danh sách thiết bị riêng tư.
  - `POST /api/public/register`: Nhận `{endpoint, name, note}` (giới hạn tần suất `10` lần / `60s` theo IP, hàng chờ tối đa `200` mục), lưu vào `pending.json` chờ chủ shop duyệt — **chưa** khởi chạy `TenantWorker`.
- **Endpoint quản trị (yêu cầu Bearer token từ `POST /api/auth/login`)**:
  - `GET /api/status`: Trạng thái đầy đủ kèm `pending_count` và `pending_devices`.
  - `POST /api/pending/approve` & `POST /api/pending/reject`: Duyệt kích hoạt `TenantWorker` (lưu `tenants.json`) hoặc từ chối xóa khỏi `pending.json`.
  - `POST /api/devices`, `POST /api/devices/delete`, `POST /api/tools/test`, `POST /api/admin/password`.

---

## Triển khai Miễn phí 0đ/tháng
- **Render.com Free Web Service** (`render.yaml`, `Dockerfile`, chạy cổng `7860`): đẩy code bằng `DAY_LEN_RENDER_MIEN_PHI.bat`.
- **Keep-Alive 24/7**: kết hợp GitHub Actions (`.github/workflows/keep-render-awake.yml`) và `cron-job.org` ping `/health` mỗi **5 phút** để tránh Render ngủ đông và giữ kết nối MCP qua đêm.
- *(Lưu ý: Hugging Face Spaces đã ngừng cung cấp Docker Space miễn phí nên bản chính thức hiện chạy trên Render Free.)*

## Biến môi trường (Environment Variables)
- `ADMIN_PASSWORD`: Mật khẩu đăng nhập trang Admin trên Render (không lưu mật khẩu thật trong tài liệu/repo).
- `GITHUB_GIST_TOKEN` & `GITHUB_GIST_ID`: Tự động sao lưu bền vững `tenants.json`, `pending.json` và `admin.json` (`token_secret`) lên GitHub Gist riêng tư khi container Render khởi động lại.
- `DEFAULT_MCP_ENDPOINTS` (hoặc `MCP_ENDPOINT`): Danh sách `wss://api.xiaozhi.me/mcp/?token=...` mặc định (cách nhau bằng dấu phẩy, tùy chọn).
- `DATA_DIR`: Thư mục lưu dữ liệu cục bộ (mặc định `/data` hoặc `./data`).
- `PORT`: Cổng HTTP server (mặc định `7860`).
