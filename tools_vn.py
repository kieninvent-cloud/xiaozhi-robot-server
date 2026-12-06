"""
Kho 21 Công Cụ MCP Thực Tế Cho Robot AI XiaoZhi Tại Việt Nam:
 1. air_quality_aqi       : Chỉ số chất lượng không khí AQI, bụi mịn PM2.5, PM10, UV
 2. bank_interest_rates   : Lãi suất gửi tiết kiệm các ngân hàng Việt Nam mới nhất
 3. commodity_prices      : Giá hàng hóa & nông sản (Cà phê, Vàng thế giới, Bạc, Dầu thô)
 4. crypto_fear_greed     : Chỉ số Tham lam & Sợ hãi thị trường Crypto hôm nay
 5. crypto_price          : Giá tiền điện tử thời gian thực (BTC, ETH, BNB, SOL, XRP, DOGE, TON...)
 6. currency_converter    : Quy đổi tiền tệ hai chiều chính xác (VNĐ <-> USD, JPY, KRW, EUR, CNY...)
 7. financial_news        : Tin tức tài chính, chứng khoán, ngân hàng, bất động sản
 8. forex_rate            : Tỷ giá ngoại tệ ngân hàng Vietcombank
 9. gas_price             : Giá xăng dầu bán lẻ Petrolimex (Vùng 1 & Vùng 2)
10. global_indices        : Chỉ số chứng khoán Việt Nam (VN-Index, VN30, HNX) & Thế giới (S&P 500, Dow Jones, Nasdaq, Nikkei)
11. gold_price            : Giá vàng SJC, vàng nhẫn 9999, DOJI, PNJ, Bảo Tín Minh Châu, Phú Quý, Mi Hồng
12. license_plate         : Tra cứu biển số xe 63 tỉnh thành Việt Nam (2 chiều: số <-> tỉnh)
13. lottery_result        : Kết quả Xổ số Kiến thiết 3 miền (XSMB, XSMT, XSMN)
14. lunar_calendar        : Lịch Âm Việt Nam, Can Chi, Giờ Hoàng Đạo & đếm ngược Tết Nguyên Đán
15. news_headlines        : Điểm tin thời sự nóng VnExpress theo 14 chuyên mục
16. phone_area_code       : Mã vùng điện thoại cố định 63 tỉnh thành & mã điện thoại quốc tế
17. phone_lookup          : Tra cứu đầu số nhà mạng di động Việt Nam & tổng đài khẩn cấp
18. realtime_info         : Tra cứu bách khoa Wikipedia Tiếng Việt & tin tức Google News thời gian thực
19. sports_score          : Tin tức, kết quả & tỉ số bóng đá / thể thao mới nhất
20. weather               : Thời tiết hiện tại & dự báo 3 ngày + tự động gợi ý mặt biểu cảm thời tiết OLED
21. read_vietnamese_poem  : Đọc nguyên văn thơ Việt Nam chính xác (Thi Viện & Wikisource)
"""

import re
import time
import unicodedata
import xml.etree.ElementTree as ET
from datetime import date, datetime
from typing import Any

import httpx
from bs4 import BeautifulSoup

from lunar_vn import VN_TZ, format_lunar_info

BROWSER_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
}
WIKI_HEADERS = {
    "User-Agent": "XiaoZhiVN-MCPHub/3.0 (https://xiaozhi.me; contact@iot.vn)"
}

_CACHE: dict[str, tuple[float, str]] = {}


def _get_cached(key: str, ttl_sec: int = 300) -> str | None:
    entry = _CACHE.get(key)
    if entry and (time.time() - entry[0]) < ttl_sec:
        return entry[1]
    return None


def _set_cached(key: str, val: str) -> str:
    _CACHE[key] = (time.time(), val)
    return val


def _norm_vi(text: str) -> str:
    """Lowercase, strip Vietnamese accents, normalize đ/Đ/ð/Ð -> d, collapse spaces."""
    s = (text or "").replace("đ", "d").replace("Đ", "d").replace("ð", "d").replace("Ð", "d")
    s = unicodedata.normalize("NFKD", s)
    s = "".join(ch for ch in s if not unicodedata.combining(ch))
    s = re.sub(r"[^\w\s]", " ", s.lower())
    return re.sub(r"\s+", " ", s).strip()


def _clean_display_vi(text: str) -> str:
    return (text or "").replace("\u00d0", "\u0110").replace("\u00f0", "\u0111")


WMO_VI = {
    0: "trời quang đãng, nắng đẹp",
    1: "trời nắng nhẹ, ít mây",
    2: "có mây rải rác, nắng nhẹ",
    3: "trời nhiều mây",
    45: "có sương mù",
    48: "sương mù dày",
    51: "mưa phùn nhẹ",
    53: "mưa phùn vừa",
    55: "mưa phùn dày",
    61: "mưa nhỏ",
    63: "mưa vừa",
    65: "mưa to",
    71: "tuyết rơi nhẹ",
    73: "tuyết rơi vừa",
    75: "tuyết rơi dày",
    80: "mưa rào nhẹ",
    81: "mưa rào vừa",
    82: "mưa rào lớn",
    95: "có dông sấm sét",
    96: "dông bão kèm mưa lớn",
    99: "dông bão dữ dội",
}


def _wmo_to_oled_face(code: int, wind_kmh: float = 0.0, is_night: bool = False) -> str:
    if code in (95, 96, 99):
        return "storm" if wind_kmh >= 40 or code >= 96 else "thunder"
    if code in (71, 73, 75, 77, 85, 86):
        return "snow"
    if code in (51, 53, 55, 56, 57, 61, 63, 65, 66, 67, 80, 81, 82):
        return "rain"
    if code in (45, 48):
        return "fog"
    if wind_kmh >= 32:
        return "wind"
    if code == 3:
        return "cloudy"
    if code in (1, 2):
        return "night" if is_night else "partly_cloudy"
    return "night" if is_night else "sun"


VN_CITIES = {
    "hà nội": ("Hà Nội", 21.0285, 105.8542),
    "hồ chí minh": ("TP. Hồ Chí Minh", 10.8231, 106.6297),
    "sài gòn": ("TP. Hồ Chí Minh", 10.8231, 106.6297),
    "tphcm": ("TP. Hồ Chí Minh", 10.8231, 106.6297),
    "tp hcm": ("TP. Hồ Chí Minh", 10.8231, 106.6297),
    "đà nẵng": ("Đà Nẵng", 16.0544, 108.2022),
    "hải phòng": ("Hải Phòng", 20.8449, 106.6881),
    "cần thơ": ("Cần Thơ", 10.0452, 105.7469),
    "huế": ("Huế", 16.4637, 107.5909),
    "nha trang": ("Nha Trang", 12.2388, 109.1967),
    "khánh hòa": ("Khánh Hòa", 12.2388, 109.1967),
    "đà lạt": ("Đà Lạt", 11.9404, 108.4583),
    "lâm đồng": ("Lâm Đồng", 11.9404, 108.4583),
    "vũng tàu": ("Vũng Tàu", 10.3460, 107.0843),
    "bình dương": ("Bình Dương", 10.9804, 106.6519),
    "đồng nai": ("Đồng Nai", 10.9574, 106.8426),
    "biên hòa": ("Biên Hòa", 10.9574, 106.8426),
    "quảng ninh": ("Quảng Ninh", 20.9599, 107.0425),
    "hạ long": ("Hạ Long", 20.9599, 107.0425),
    "thanh hóa": ("Thanh Hóa", 19.8067, 105.7852),
    "nghệ an": ("Nghệ An", 18.6796, 105.6813),
    "vinh": ("TP. Vinh", 18.6796, 105.6813),
    "hà tĩnh": ("Hà Tĩnh", 18.3428, 105.9057),
    "bắc ninh": ("Bắc Ninh", 21.1861, 106.0763),
    "bắc giang": ("Bắc Giang", 21.2731, 106.1946),
    "hải dương": ("Hải Dương", 20.9373, 106.3146),
    "hưng yên": ("Hưng Yên", 20.6464, 106.0511),
    "thái nguyên": ("Thái Nguyên", 21.5942, 105.8482),
    "nam định": ("Nam Định", 20.4388, 106.1621),
    "thái bình": ("Thái Bình", 20.4463, 106.3366),
    "ninh bình": ("Ninh Bình", 20.2506, 105.9745),
    "hà nam": ("Hà Nam", 20.5411, 105.9139),
    "vĩnh phúc": ("Vĩnh Phúc", 21.3089, 105.6049),
    "phú thọ": ("Phú Thọ", 21.3227, 105.4020),
    "lào cai": ("Lào Cai", 22.4856, 103.9707),
    "sapa": ("Sa Pa", 22.3364, 103.8438),
    "sa pa": ("Sa Pa", 22.3364, 103.8438),
    "hà giang": ("Hà Giang", 22.8233, 104.9836),
    "sơn la": ("Sơn La", 21.3256, 103.9188),
    "điện biên": ("Điện Biên", 21.3860, 103.0230),
    "lạng sơn": ("Lạng Sơn", 21.8537, 106.7615),
    "cao bằng": ("Cao Bằng", 22.6657, 106.2579),
    "quy nhơn": ("Quy Nhơn", 13.7830, 109.2197),
    "bình định": ("Bình Định", 13.7830, 109.2197),
    "buôn ma thuột": ("Buôn Ma Thuột", 12.6667, 108.0500),
    "đắk lắk": ("Đắk Lắk", 12.6667, 108.0500),
    "gia lai": ("Gia Lai", 13.9833, 108.0000),
    "pleiku": ("Pleiku", 13.9833, 108.0000),
    "cà mau": ("Cà Mau", 9.1769, 105.1524),
    "kiên giang": ("Kiên Giang", 10.0125, 105.0809),
    "phú quốc": ("Phú Quốc", 10.2270, 103.9632),
    "an giang": ("An Giang", 10.3864, 105.4352),
    "tiền giang": ("Tiền Giang", 10.3600, 106.3600),
    "bến tre": ("Bến Tre", 10.2434, 106.3756),
}


async def _resolve_coords(client: httpx.AsyncClient, location: str) -> tuple[str, float, float]:
    loc_clean = (location or "Hà Nội").strip()
    low_norm = _norm_vi(loc_clean)
    for k, v in VN_CITIES.items():
        if _norm_vi(k) in low_norm:
            return v
    try:
        rg = await client.get(
            "https://geocoding-api.open-meteo.com/v1/search",
            params={"name": loc_clean, "count": 1, "language": "vi", "format": "json"},
        )
        results = (rg.json() or {}).get("results") or []
        if results:
            return (
                _clean_display_vi(results[0].get("name", loc_clean)),
                float(results[0]["latitude"]),
                float(results[0]["longitude"]),
            )
    except Exception:
        pass
    return "Hà Nội", 21.0285, 105.8542


# ---------------------------------------------------------------------------
# 1. WEATHER (with OLED Face Matching!)
# ---------------------------------------------------------------------------
async def tool_weather(location: str = "Hà Nội") -> str:
    loc_clean = (location or "Hà Nội").strip()
    cache_key = f"weather:{_norm_vi(loc_clean)}"
    cached = _get_cached(cache_key, ttl_sec=300)
    if cached:
        return cached

    async with httpx.AsyncClient(timeout=8.0) as client:
        city_name, lat, lon = await _resolve_coords(client, loc_clean)
        r = await client.get(
            "https://api.open-meteo.com/v1/forecast",
            params={
                "latitude": lat,
                "longitude": lon,
                "current": "temperature_2m,relative_humidity_2m,apparent_temperature,weather_code,wind_speed_10m,is_day",
                "daily": "weather_code,temperature_2m_max,temperature_2m_min,precipitation_probability_max,uv_index_max",
                "timezone": "Asia/Bangkok",
                "forecast_days": 3,
            },
        )
        data = r.json()
        cur = data.get("current", {})
        daily = data.get("daily", {})

        temp = round(cur.get("temperature_2m", 25), 1)
        feels = round(cur.get("apparent_temperature", temp), 1)
        hum = round(cur.get("relative_humidity_2m", 75))
        wind = round(cur.get("wind_speed_10m", 10), 1)
        wcode = int(cur.get("weather_code", 1))
        is_night = cur.get("is_day", 1) == 0
        desc = WMO_VI.get(wcode, "trời mát mẻ")
        oled_face = _wmo_to_oled_face(wcode, wind, is_night)

        dates = daily.get("time") or []
        t_max = daily.get("temperature_2m_max") or []
        t_min = daily.get("temperature_2m_min") or []
        rain_p = daily.get("precipitation_probability_max") or []
        w_codes = daily.get("weather_code") or []

        forecast_lines = []
        for idx in range(min(3, len(dates))):
            label = "Hôm nay" if idx == 0 else ("Ngày mai" if idx == 1 else "Ngày kia")
            d_desc = WMO_VI.get(w_codes[idx] if idx < len(w_codes) else 1, "")
            forecast_lines.append(
                f"• {label} ({dates[idx]}): {round(t_min[idx])}°C - {round(t_max[idx])}°C, {d_desc}, khả năng mưa {rain_p[idx]}%"
            )

        res = (
            f"Thời tiết tại {city_name} hiện tại: {temp}°C ({desc}), cảm giác như {feels}°C, "
            f"độ ẩm {hum}%, gió {wind} km/h.\nDự báo 3 ngày:\n"
            + "\n".join(forecast_lines)
            + f"\n[Biểu cảm màn hình OLED phù hợp: '{oled_face}' — nếu có công cụ self.screen.set_face hãy gọi self.screen.set_face(face='{oled_face}')]"
        )
        return _set_cached(cache_key, res)


# ---------------------------------------------------------------------------
# 2. AIR QUALITY AQI
# ---------------------------------------------------------------------------
def _aqi_level_vi(aqi: int) -> str:
    if aqi <= 50:
        return "Tốt (Trong lành, an toàn cho mọi hoạt động ngoài trời)"
    if aqi <= 100:
        return "Trung bình (Chấp nhận được, người nhạy cảm nên hạn chế vận động mạnh lâu ngoài trời)"
    if aqi <= 150:
        return "Kém cho nhóm nhạy cảm (Nên đeo khẩu trang chống bụi mịn khi ra đường)"
    if aqi <= 200:
        return "Xấu / Ô nhiễm (Mọi người nên đeo khẩu trang PM2.5 và hạn chế ở ngoài lâu)"
    if aqi <= 300:
        return "Rất xấu / Ô nhiễm nặng (Cảnh báo sức khỏe, tránh hoạt động ngoài trời)"
    return "Nguy hại (Khẩn cấp về sức khỏe, nên đóng cửa và bật máy lọc không khí)"


async def tool_air_quality_aqi(location: str = "Hà Nội") -> str:
    loc_clean = (location or "Hà Nội").strip()
    cache_key = f"aqi:{_norm_vi(loc_clean)}"
    cached = _get_cached(cache_key, ttl_sec=300)
    if cached:
        return cached

    async with httpx.AsyncClient(timeout=8.0) as client:
        city_name, lat, lon = await _resolve_coords(client, loc_clean)
        r = await client.get(
            "https://air-quality-api.open-meteo.com/v1/air-quality",
            params={
                "latitude": lat,
                "longitude": lon,
                "current": "us_aqi,pm2_5,pm10,uv_index,carbon_monoxide,nitrogen_dioxide,ozone",
                "timezone": "Asia/Bangkok",
            },
        )
        cur = (r.json() or {}).get("current", {})
        aqi = int(round(cur.get("us_aqi") or 0))
        pm25 = round(cur.get("pm2_5") or 0.0, 1)
        pm10 = round(cur.get("pm10") or 0.0, 1)
        uv = round(cur.get("uv_index") or 0.0, 1)
        level = _aqi_level_vi(aqi)
        res = (
            f"Chất lượng không khí tại {city_name} hiện tại:\n"
            f"• Chỉ số US AQI: {aqi} — Mức {level}\n"
            f"• Bụi mịn PM2.5: {pm25} µg/m³ | Bụi PM10: {pm10} µg/m³ | Chỉ số tia UV: {uv}"
        )
        return _set_cached(cache_key, res)


# ---------------------------------------------------------------------------
# 3. GOLD PRICE
# ---------------------------------------------------------------------------
def _chi_to_luong_str(price_chi_str: str) -> str:
    digits = re.sub(r"[^\d]", "", price_chi_str)
    if not digits:
        return price_chi_str
    val_chi = int(digits)
    val_luong = val_chi * 10
    trieu = val_luong / 1_000_000
    return f"{trieu:.2f} triệu đồng/lượng ({val_chi:,}đ/chỉ)".replace(",", ".")


GOLD_BRANDS = [
    ("SJC", ("sjc",), "https://webgia.com/gia-vang/sjc/"),
    ("DOJI", ("doji",), "https://webgia.com/gia-vang/doji/"),
    ("PNJ", ("pnj",), "https://webgia.com/gia-vang/pnj/"),
    ("Bảo Tín Minh Châu", ("bao tin minh chau", "btmc", "bao tin"), "https://webgia.com/gia-vang/bao-tin-minh-chau/"),
    ("Phú Quý", ("phu quy",), "https://webgia.com/gia-vang/phu-quy/"),
    ("Mi Hồng", ("mi hong",), "https://webgia.com/gia-vang/mi-hong/"),
]


async def tool_gold_price(brand: str = "all") -> str:
    norm_b = _norm_vi(brand or "all")
    cache_key = f"gold:{norm_b or 'all'}"
    cached = _get_cached(cache_key, ttl_sec=300)
    if cached:
        return cached

    want_ring = any(k in norm_b for k in ("nhan", "9999", "tron"))
    matched_brands = [
        (label, url)
        for label, aliases, url in GOLD_BRANDS
        if norm_b and norm_b not in ("all", "tat ca") and any(a in norm_b for a in aliases)
    ]
    targets = matched_brands if matched_brands else [(label, url) for label, _, url in GOLD_BRANDS[:3]]

    lines = []
    async with httpx.AsyncClient(timeout=8.0, follow_redirects=True, headers=BROWSER_HEADERS) as client:
        for label, url in targets:
            try:
                r = await client.get(url)
                if r.status_code != 200:
                    continue
                soup = BeautifulSoup(r.text, "html.parser")
                all_rows = []
                for tr in soup.select("table tr"):
                    cells = [td.get_text(" ", strip=True) for td in tr.find_all(["th", "td"])]
                    if len(cells) >= 3 and re.search(r"\d+\.\d{3}\.\d{3}", cells[-2]) and re.search(r"\d+\.\d{3}\.\d{3}", cells[-1]):
                        name = " - ".join(cells[:-2])
                        buy = _chi_to_luong_str(cells[-2])
                        sell = _chi_to_luong_str(cells[-1])
                        all_rows.append((name, buy, sell))
                if want_ring:
                    ring_rows = [row for row in all_rows if any(k in _norm_vi(row[0]) for k in ("nhan", "9999", "tron"))]
                    chosen = ring_rows[:2] if ring_rows else all_rows[:2]
                else:
                    chosen = all_rows[:2]
                for name, buy, sell in chosen:
                    lines.append(f"• [{label}] {name}: Mua vào {buy} | Bán ra {sell}")
            except Exception:
                continue

        # World gold price XAU/USD
        if not matched_brands or "the gioi" in norm_b or "xau" in norm_b:
            try:
                ry = await client.get("https://query1.finance.yahoo.com/v8/finance/chart/GC=F", params={"interval": "1d", "range": "2d"})
                meta = (((ry.json() or {}).get("chart", {}).get("result") or [{}])[0]).get("meta", {})
                if meta.get("regularMarketPrice"):
                    lines.append(f"• [Thế giới] Giá vàng quốc tế (XAU/USD): {meta['regularMarketPrice']:,.1f} USD/ounce")
            except Exception:
                pass

    if not lines:
        return "Hiện tại chưa lấy được bảng giá vàng trực tuyến, vui lòng thử lại sau ít phút."

    now_str = datetime.now(VN_TZ).strftime("%H:%M ngày %d/%m/%Y")
    return _set_cached(cache_key, f"Bảng giá vàng cập nhật lúc {now_str}:\n" + "\n".join(lines))


# ---------------------------------------------------------------------------
# 4. GAS / FUEL PRICE
# ---------------------------------------------------------------------------
async def tool_gas_price() -> str:
    cached = _get_cached("fuel_vn", ttl_sec=600)
    if cached:
        return cached

    rows = []
    async with httpx.AsyncClient(timeout=8.0, follow_redirects=True, headers=BROWSER_HEADERS) as client:
        try:
            r = await client.get("https://webgia.com/gia-xang-dau/petrolimex/")
            if r.status_code == 200:
                soup = BeautifulSoup(r.text, "html.parser")
                for tr in soup.select("table tr"):
                    cells = [td.get_text(" ", strip=True) for td in tr.find_all(["th", "td"])]
                    if len(cells) >= 3 and re.search(r"\d{2}[.,]\d{3}", cells[1]) and re.search(r"\d{2}[.,]\d{3}", cells[2]):
                        rows.append(f"• {cells[0]}: Vùng 1 giá {cells[1]} đ/lít | Vùng 2 giá {cells[2]} đ/lít")
        except Exception:
            pass

    if not rows:
        return "Hiện chưa lấy được bảng giá xăng dầu Petrolimex mới nhất, vui lòng thử lại sau."

    now_str = datetime.now(VN_TZ).strftime("%d/%m/%Y")
    return _set_cached("fuel_vn", f"Bảng giá bán lẻ xăng dầu Petrolimex hôm nay ({now_str}):\n" + "\n".join(rows[:6]))


# ---------------------------------------------------------------------------
# 5 & 6. FOREX RATE & CURRENCY CONVERTER
# ---------------------------------------------------------------------------
CURRENCY_ALIASES = {
    "do la my": "USD", "do la": "USD", "dola": "USD", "do my": "USD", "usd": "USD",
    "yen nhat": "JPY", "yen": "JPY", "jpy": "JPY",
    "euro": "EUR", "chau au": "EUR", "eur": "EUR",
    "won han": "KRW", "won": "KRW", "krw": "KRW",
    "bang anh": "GBP", "gbp": "GBP",
    "do uc": "AUD", "do la uc": "AUD", "aud": "AUD",
    "nhan dan te": "CNY", "trung quoc": "CNY", "ndt": "CNY", "cny": "CNY",
    "baht": "THB", "thai lan": "THB", "thb": "THB",
    "do sing": "SGD", "singapore": "SGD", "sgd": "SGD",
    "do canada": "CAD", "cad": "CAD",
    "franc thuy si": "CHF", "chf": "CHF",
    "dong viet nam": "VND", "viet nam dong": "VND", "vnd": "VND", "vnđ": "VND",
    "tat ca": "ALL",
}


def _resolve_currency_code(raw: str, default: str = "USD") -> str:
    s = (raw or default).strip()
    norm = _norm_vi(s)
    for alias, code in CURRENCY_ALIASES.items():
        if alias == norm or (len(alias) >= 4 and alias in norm):
            return code
    up = s.upper()
    return up if len(up) == 3 and up.isalpha() else default


async def _fetch_vcb_rates_dict(client: httpx.AsyncClient) -> dict[str, tuple[str, float, float]]:
    """Returns {CODE: (Name, TransferBuyVND, SellVND)}."""
    out: dict[str, tuple[str, float, float]] = {}
    r = await client.get("https://portal.vietcombank.com.vn/Usercontrols/TVPortal.TyGia/pXML.aspx")
    if r.status_code == 200:
        root = ET.fromstring(r.text)
        for el in root.findall(".//Exrate"):
            code = (el.attrib.get("CurrencyCode") or "").strip().upper()
            name = (el.attrib.get("CurrencyName") or "").strip()
            tr_str = (el.attrib.get("Transfer") or "0").replace(",", "")
            sl_str = (el.attrib.get("Sell") or "0").replace(",", "")
            try:
                buy = float(tr_str) if tr_str != "-" else 0.0
            except ValueError:
                buy = 0.0
            try:
                sell = float(sl_str) if sl_str != "-" else buy
            except ValueError:
                sell = buy
            if code and (buy > 0 or sell > 0):
                out[code] = (name, buy or sell, sell or buy)
    return out


async def tool_forex_rate(currency: str = "USD") -> str:
    cur_q = _resolve_currency_code(currency, "USD")
    cache_key = f"fx:{cur_q}"
    cached = _get_cached(cache_key, ttl_sec=600)
    if cached:
        return cached

    lines = []
    async with httpx.AsyncClient(timeout=8.0, headers=BROWSER_HEADERS) as client:
        try:
            rates = await _fetch_vcb_rates_dict(client)
            targets = ["USD", "EUR", "JPY", "KRW", "GBP", "AUD", "SGD", "CNY", "THB"]
            if cur_q not in ("ALL", "VND"):
                codes = [cur_q] + (["USD"] if cur_q != "USD" else [])
            else:
                codes = targets
            for c in codes:
                if c in rates:
                    name, buy, sell = rates[c]
                    lines.append(f"• {c} ({name}): Mua chuyển khoản {buy:,.2f} VNĐ | Bán ra {sell:,.2f} VNĐ")
        except Exception:
            pass

    if not lines:
        return "Chưa tra cứu được tỷ giá ngoại tệ lúc này, vui lòng thử lại sau."
    return _set_cached(cache_key, "Tỷ giá ngoại tệ ngân hàng Vietcombank mới nhất:\n" + "\n".join(lines))


async def tool_currency_converter(amount: float = 100.0, from_currency: str = "USD", to_currency: str = "VND") -> str:
    src = _resolve_currency_code(from_currency, "USD")
    dst = _resolve_currency_code(to_currency, "VND")
    try:
        amt = float(amount)
    except Exception:
        amt = 1.0

    async with httpx.AsyncClient(timeout=8.0, headers=BROWSER_HEADERS) as client:
        rates = await _fetch_vcb_rates_dict(client)
        rates["VND"] = ("Việt Nam Đồng", 1.0, 1.0)
        if src not in rates or dst not in rates:
            return f"Hiện chưa hỗ trợ mã ngoại tệ '{src}' hoặc '{dst}' trên bảng tỷ giá Vietcombank."

        src_mid = (rates[src][1] + rates[src][2]) / 2.0
        dst_mid = (rates[dst][1] + rates[dst][2]) / 2.0
        vnd_val = amt * src_mid
        converted = vnd_val / dst_mid if dst_mid > 0 else 0.0

        if dst == "VND":
            return (
                f"Quy đổi tiền tệ (theo tỷ giá Vietcombank):\n"
                f"• {amt:,.2f} {src} ≈ {converted:,.0f} VNĐ (Tỷ giá trung bình: 1 {src} ≈ {src_mid:,.2f} VNĐ)"
            )
        if src == "VND":
            return (
                f"Quy đổi tiền tệ (theo tỷ giá Vietcombank):\n"
                f"• {amt:,.0f} VNĐ ≈ {converted:,.2f} {dst} (Tỷ giá trung bình: 1 {dst} ≈ {dst_mid:,.2f} VNĐ)"
            )
        return (
            f"Quy đổi tiền tệ (theo tỷ giá Vietcombank):\n"
            f"• {amt:,.2f} {src} ≈ {converted:,.2f} {dst} (~ {vnd_val:,.0f} VNĐ)"
        )


# ---------------------------------------------------------------------------
# 7. BANK INTEREST RATES
# ---------------------------------------------------------------------------
async def tool_bank_interest_rates(bank: str = "all") -> str:
    b_norm = _norm_vi(bank or "all")
    cache_key = f"bankrate:{b_norm}"
    cached = _get_cached(cache_key, ttl_sec=1800)
    if cached:
        return cached

    rows_out = []
    async with httpx.AsyncClient(timeout=9.0, follow_redirects=True, headers=BROWSER_HEADERS) as client:
        try:
            r = await client.get("https://timo.vn/blogs/lai-suat-gui-tiet-kiem-ngan-hang-nao-cao-nhat/")
            if r.status_code == 200:
                soup = BeautifulSoup(r.text, "html.parser")
                priority = ("vietcombank", "bidv", "vietinbank", "agribank", "techcombank", "mbbank", "mb", "acb", "vpbank", "sacombank", "tpbank")
                all_banks = []
                for tr in soup.select("table tr")[1:]:
                    cells = [td.get_text(" ", strip=True) for td in tr.find_all(["th", "td"])]
                    if len(cells) >= 6 and "%" in " ".join(cells[1:]):
                        bname = cells[0]
                        all_banks.append((bname, cells))
                if b_norm and b_norm not in ("all", "tat ca"):
                    picked = [item for item in all_banks if b_norm in _norm_vi(item[0])]
                else:
                    picked = [item for item in all_banks if any(p in _norm_vi(item[0]) for p in priority)]
                if not picked:
                    picked = all_banks[:8]
                for bname, c in picked[:8]:
                    rows_out.append(f"• {bname}: 1T {c[1]} | 3T {c[2]} | 6T {c[3]} | 12T {c[4]} | 24T {c[6] if len(c) > 6 else c[-1]}")
        except Exception:
            pass

    if not rows_out:
        rows_out = [
            "• Nhóm Big4 (Vietcombank, BIDV, VietinBank, Agribank): 1-2 tháng ~1.6-2.1%/năm | 6 tháng ~3.0-3.5%/năm | 12-24 tháng ~4.7-5.0%/năm",
            "• Nhóm NHTM Cổ phần (MB, Techcombank, ACB, VPBank, Sacombank): 6 tháng ~4.3-5.2%/năm | 12 tháng ~5.2-6.1%/năm",
        ]

    res = "Bảng lãi suất gửi tiết kiệm ngân hàng tại Việt Nam (%/năm):\n" + "\n".join(rows_out)
    return _set_cached(cache_key, res)


# ---------------------------------------------------------------------------
# 8 & 9. CRYPTO PRICE & CRYPTO FEAR/GREED
# ---------------------------------------------------------------------------
CRYPTO_MAP = {
    "btc": ("bitcoin", "Bitcoin (BTC)"),
    "bitcoin": ("bitcoin", "Bitcoin (BTC)"),
    "eth": ("ethereum", "Ethereum (ETH)"),
    "ethereum": ("ethereum", "Ethereum (ETH)"),
    "bnb": ("binancecoin", "BNB"),
    "sol": ("solana", "Solana (SOL)"),
    "solana": ("solana", "Solana (SOL)"),
    "xrp": ("ripple", "Ripple (XRP)"),
    "doge": ("dogecoin", "Dogecoin (DOGE)"),
    "dogecoin": ("dogecoin", "Dogecoin (DOGE)"),
    "ton": ("the-open-network", "Toncoin (TON)"),
    "ada": ("cardano", "Cardano (ADA)"),
    "trx": ("tron", "TRON (TRX)"),
}


async def tool_crypto_price(symbol: str = "BTC") -> str:
    s_norm = _norm_vi(symbol or "BTC")
    cache_key = f"crypto:{s_norm}"
    cached = _get_cached(cache_key, ttl_sec=180)
    if cached:
        return cached

    chosen_ids = []
    for k, (cid, label) in CRYPTO_MAP.items():
        if k in s_norm.split() or k == s_norm:
            if (cid, label) not in chosen_ids:
                chosen_ids.append((cid, label))
    if not chosen_ids or s_norm in ("all", "tat ca", "crypto"):
        chosen_ids = [
            ("bitcoin", "Bitcoin (BTC)"),
            ("ethereum", "Ethereum (ETH)"),
            ("binancecoin", "BNB"),
            ("solana", "Solana (SOL)"),
            ("ripple", "Ripple (XRP)"),
        ]

    ids_param = ",".join(cid for cid, _ in chosen_ids)
    lines = []
    async with httpx.AsyncClient(timeout=8.0, headers=BROWSER_HEADERS) as client:
        r = await client.get(
            "https://api.coingecko.com/api/v3/simple/price",
            params={"ids": ids_param, "vs_currencies": "usd,vnd", "include_24hr_change": "true"},
        )
        data = r.json() or {}
        for cid, label in chosen_ids:
            if cid in data:
                d = data[cid]
                usd = d.get("usd", 0)
                vnd = d.get("vnd", 0)
                chg = d.get("usd_24h_change")
                chg_txt = f" ({chg:+.2f}% 24h)" if isinstance(chg, (int, float)) else ""
                lines.append(f"• {label}: {usd:,.2f} USD (~{vnd:,.0f} VNĐ){chg_txt}")

    if not lines:
        return "Hiện chưa lấy được giá tiền điện tử trực tuyến, vui lòng thử lại sau."
    return _set_cached(cache_key, "Giá tiền điện tử cập nhật thời gian thực:\n" + "\n".join(lines))


FNG_VI = {
    "Extreme Fear": "Cực kỳ sợ hãi (Thị trường bi quan mạnh)",
    "Fear": "Sợ hãi (Nhà đầu tư thận trọng)",
    "Neutral": "Trung lập (Tâm lý cân bằng)",
    "Greed": "Tham lam (Thị trường hưng phấn)",
    "Extreme Greed": "Cực kỳ tham lam (Thị trường quá nóng)",
}


async def tool_crypto_fear_greed() -> str:
    cached = _get_cached("crypto_fng", ttl_sec=900)
    if cached:
        return cached

    async with httpx.AsyncClient(timeout=8.0, headers=BROWSER_HEADERS) as client:
        r = await client.get("https://api.alternative.me/fng/", params={"limit": 2})
        items = (r.json() or {}).get("data") or []
        if not items:
            return "Chưa lấy được chỉ số Fear & Greed lúc này."
        cur = items[0]
        val = cur.get("value", "50")
        cls_en = cur.get("value_classification", "Neutral")
        cls_vi = FNG_VI.get(cls_en, cls_en)
        prev_txt = ""
        if len(items) > 1:
            prev_txt = f"\n• Hôm qua: {items[1].get('value')}/100 ({FNG_VI.get(items[1].get('value_classification', ''), '')})"
        res = f"Chỉ số Tâm lý Thị trường Crypto (Fear & Greed Index) hôm nay:\n• Điểm số: {val}/100 — {cls_vi}{prev_txt}"
        return _set_cached("crypto_fng", res)


# ---------------------------------------------------------------------------
# 10. GLOBAL & VIETNAM STOCK INDICES
# ---------------------------------------------------------------------------
async def tool_global_indices(market: str = "all") -> str:
    m_norm = _norm_vi(market or "all")
    cache_key = f"indices:{m_norm}"
    cached = _get_cached(cache_key, ttl_sec=300)
    if cached:
        return cached

    lines = []
    async with httpx.AsyncClient(timeout=8.0, headers=BROWSER_HEADERS) as client:
        # 1. Vietnam stock indices (SSI iBoard)
        if m_norm in ("all", "tat ca", "vn", "viet nam", "vnindex", "vn index", "chung khoan"):
            for idx_code, label in [("VNINDEX", "VN-Index (HOSE)"), ("VN30", "VN30"), ("HNXIndex", "HNX-Index")]:
                try:
                    rv = await client.get(f"https://iboard-query.ssi.com.vn/exchange-index/{idx_code}")
                    d = (rv.json() or {}).get("data") or {}
                    val = d.get("indexValue")
                    prev = d.get("prevIndexValue")
                    if val:
                        diff = (val - prev) if prev else 0.0
                        pct = (diff / prev * 100.0) if prev else 0.0
                        lines.append(f"• {label}: {val:,.2f} điểm ({diff:+.2f} | {pct:+.2f}%)")
                except Exception:
                    continue

        # 2. Global stock indices (Yahoo Finance)
        if m_norm not in ("vn", "vnindex", "vn index"):
            for sym, label in [
                ("^DJI", "Dow Jones (Mỹ)"),
                ("^GSPC", "S&P 500 (Mỹ)"),
                ("^IXIC", "Nasdaq (Mỹ)"),
                ("^N225", "Nikkei 225 (Nhật)"),
                ("^HSI", "Hang Seng (Hồng Kông)"),
            ]:
                try:
                    ry = await client.get(f"https://query1.finance.yahoo.com/v8/finance/chart/{sym}", params={"interval": "1d", "range": "2d"})
                    meta = (((ry.json() or {}).get("chart", {}).get("result") or [{}])[0]).get("meta", {})
                    price = meta.get("regularMarketPrice")
                    prev = meta.get("chartPreviousClose")
                    if price:
                        diff = (price - prev) if prev else 0.0
                        pct = (diff / prev * 100.0) if prev else 0.0
                        lines.append(f"• {label}: {price:,.2f} ({diff:+.2f} | {pct:+.2f}%)")
                except Exception:
                    continue

    if not lines:
        return "Hiện chưa lấy được dữ liệu chỉ số chứng khoán, vui lòng thử lại sau."
    return _set_cached(cache_key, "Chỉ số chứng khoán Việt Nam & Thế giới cập nhật mới nhất:\n" + "\n".join(lines))


# ---------------------------------------------------------------------------
# 11. COMMODITY PRICES (Coffee, Gold, Silver, Crude Oil, Agricultural news)
# ---------------------------------------------------------------------------
async def tool_commodity_prices(item: str = "all") -> str:
    i_norm = _norm_vi(item or "all")
    cache_key = f"commodity:{i_norm}"
    cached = _get_cached(cache_key, ttl_sec=600)
    if cached:
        return cached

    lines = []
    async with httpx.AsyncClient(timeout=8.0, follow_redirects=True, headers=BROWSER_HEADERS) as client:
        # Coffee futures on giacaphe.com + domestic headlines
        if any(k in i_norm for k in ("all", "tat ca", "ca phe", "coffee", "nong san", "tieu", "gao")):
            try:
                rc = await client.get("https://giacaphe.com/gia-ca-phe-noi-dia/")
                if rc.status_code == 200:
                    sc = BeautifulSoup(rc.text, "html.parser")
                    tables = sc.select("table")
                    if len(tables) >= 1:
                        r_cells = [td.get_text(" ", strip=True) for td in tables[0].select("tr")[1].find_all(["td", "th"])]
                        if len(r_cells) >= 3:
                            lines.append(f"• Cà phê Robusta (Sàn London kỳ hạn {r_cells[0]}): {r_cells[1]} USD/tấn ({r_cells[2]})")
                    if len(tables) >= 2:
                        a_cells = [td.get_text(" ", strip=True) for td in tables[1].select("tr")[1].find_all(["td", "th"])]
                        if len(a_cells) >= 3:
                            lines.append(f"• Cà phê Arabica (Sàn New York kỳ hạn {a_cells[0]}): {a_cells[1]} cent/lb ({a_cells[2]})")
            except Exception:
                pass

            try:
                rn = await client.get(
                    "https://news.google.com/rss/search",
                    params={"q": "giá cà phê giá tiêu hôm nay Tây Nguyên", "hl": "vi", "gl": "VN", "ceid": "VN:vi"},
                )
                if rn.status_code == 200:
                    root = ET.fromstring(rn.text)
                    for it in root.findall(".//item")[:2]:
                        if it.findtext("title"):
                            lines.append(f"• [Nông sản VN]: {it.findtext('title')}")
            except Exception:
                pass

        # Global commodities (Yahoo Finance)
        for sym, label, unit in [
            ("CL=F", "Dầu thô WTI", "USD/thùng"),
            ("BZ=F", "Dầu thô Brent", "USD/thùng"),
            ("GC=F", "Vàng quốc tế", "USD/ounce"),
            ("SI=F", "Bạc quốc tế", "USD/ounce"),
        ]:
            try:
                ry = await client.get(f"https://query1.finance.yahoo.com/v8/finance/chart/{sym}", params={"interval": "1d", "range": "2d"})
                meta = (((ry.json() or {}).get("chart", {}).get("result") or [{}])[0]).get("meta", {})
                p = meta.get("regularMarketPrice")
                prev = meta.get("chartPreviousClose")
                if p:
                    pct = ((p - prev) / prev * 100.0) if prev else 0.0
                    lines.append(f"• {label}: {p:,.2f} {unit} ({pct:+.2f}%)")
            except Exception:
                continue

    if not lines:
        return "Hiện chưa lấy được bảng giá hàng hóa trực tuyến."
    return _set_cached(cache_key, "Bảng giá hàng hóa & nông sản thế giới / Việt Nam:\n" + "\n".join(lines))


# ---------------------------------------------------------------------------
# 12, 15, 19. NEWS HEADLINES, FINANCIAL NEWS & SPORTS SCORE
# ---------------------------------------------------------------------------
VNEXPRESS_FEEDS = {
    "mới nhất": ("Tin mới nhất", "https://vnexpress.net/rss/tin-moi-nhat.rss"),
    "thời sự": ("Thời sự", "https://vnexpress.net/rss/thoi-su.rss"),
    "kinh doanh": ("Kinh doanh", "https://vnexpress.net/rss/kinh-doanh.rss"),
    "công nghệ": ("Công nghệ", "https://vnexpress.net/rss/so-hoa.rss"),
    "thế giới": ("Thế giới", "https://vnexpress.net/rss/the-gioi.rss"),
    "thể thao": ("Thể thao", "https://vnexpress.net/rss/the-thao.rss"),
    "giải trí": ("Giải trí", "https://vnexpress.net/rss/giai-tri.rss"),
    "sức khỏe": ("Sức khỏe", "https://vnexpress.net/rss/suc-khoe.rss"),
    "giáo dục": ("Giáo dục", "https://vnexpress.net/rss/giao-duc.rss"),
    "pháp luật": ("Pháp luật", "https://vnexpress.net/rss/phap-luat.rss"),
    "đời sống": ("Đời sống", "https://vnexpress.net/rss/gia-dinh.rss"),
    "du lịch": ("Du lịch", "https://vnexpress.net/rss/du-lich.rss"),
    "khoa học": ("Khoa học", "https://vnexpress.net/rss/khoa-hoc.rss"),
    "xe": ("Xe", "https://vnexpress.net/rss/oto-xe-may.rss"),
}

VNEXPRESS_SYNONYMS = {
    "bong da": "thể thao", "football": "thể thao", "tennis": "thể thao",
    "chung khoan": "kinh doanh", "tai chinh": "kinh doanh", "kinh te": "kinh doanh", "bat dong san": "kinh doanh",
    "so hoa": "công nghệ", "dien thoai": "công nghệ", "phan mem": "công nghệ",
    "quoc te": "thế giới",
    "showbiz": "giải trí", "am nhac": "giải trí", "dien anh": "giải trí",
    "y te": "sức khỏe", "dinh duong": "sức khỏe",
    "hoc sinh": "giáo dục", "dai hoc": "giáo dục", "thi cu": "giáo dục",
    "an ninh": "pháp luật",
    "o to": "xe", "xe may": "xe",
}


async def tool_news_headlines(topic: str = "mới nhất") -> str:
    t_norm = _norm_vi(topic or "mới nhất")
    chosen_topic, feed_url = VNEXPRESS_FEEDS["mới nhất"]
    matched = False
    for k, (label, u) in VNEXPRESS_FEEDS.items():
        if _norm_vi(k) in t_norm:
            chosen_topic, feed_url = label, u
            matched = True
            break
    if not matched:
        for syn, canonical in VNEXPRESS_SYNONYMS.items():
            if syn in t_norm:
                chosen_topic, feed_url = VNEXPRESS_FEEDS[canonical]
                break

    cache_key = f"news:{chosen_topic}"
    cached = _get_cached(cache_key, ttl_sec=300)
    if cached:
        return cached

    async with httpx.AsyncClient(timeout=8.0, headers=BROWSER_HEADERS, follow_redirects=True) as client:
        r = await client.get(feed_url)
        root = ET.fromstring(r.text)
        items = []
        for it in root.findall(".//item")[:6]:
            title = (it.findtext("title") or "").strip()
            desc_html = it.findtext("description") or ""
            desc = BeautifulSoup(desc_html, "html.parser").get_text(" ", strip=True)
            items.append(f"• {title}: {desc}")
        if not items:
            return "Hiện chưa lấy được bản tin mới."
        return _set_cached(cache_key, f"Điểm tin VnExpress ({chosen_topic}):\n" + "\n".join(items))


async def tool_financial_news(topic: str = "") -> str:
    q = (topic or "").strip()
    if not q or _norm_vi(q) in ("all", "tat ca", "kinh doanh", "tai chinh"):
        return await tool_news_headlines("kinh doanh")
    async with httpx.AsyncClient(timeout=8.0, headers=BROWSER_HEADERS, follow_redirects=True) as client:
        rn = await client.get(
            "https://news.google.com/rss/search",
            params={"q": f"{q} tài chính chứng khoán kinh tế", "hl": "vi", "gl": "VN", "ceid": "VN:vi"},
        )
        root = ET.fromstring(rn.text)
        items = [f"• {it.findtext('title')}" for it in root.findall(".//item")[:6] if it.findtext("title")]
        if items:
            return f"Tin tức tài chính & kinh doanh ({q}):\n" + "\n".join(items)
    return await tool_news_headlines("kinh doanh")


async def tool_sports_score(query: str = "bóng đá") -> str:
    q = (query or "bóng đá").strip()
    cache_key = f"sports:{_norm_vi(q)}"
    cached = _get_cached(cache_key, ttl_sec=240)
    if cached:
        return cached

    lines = []
    async with httpx.AsyncClient(timeout=8.0, headers=BROWSER_HEADERS, follow_redirects=True) as client:
        try:
            rn = await client.get(
                "https://news.google.com/rss/search",
                params={"q": f"kết quả tỉ số {q}", "hl": "vi", "gl": "VN", "ceid": "VN:vi"},
            )
            if rn.status_code == 200:
                root = ET.fromstring(rn.text)
                for it in root.findall(".//item")[:5]:
                    if it.findtext("title"):
                        lines.append(f"• {it.findtext('title')}")
        except Exception:
            pass
        if not lines:
            return await tool_news_headlines("thể thao")

    return _set_cached(cache_key, f"Cập nhật kết quả & tin thể thao ({q}):\n" + "\n".join(lines))


# ---------------------------------------------------------------------------
# 13 & 14. LOTTERY RESULT & LUNAR CALENDAR
# ---------------------------------------------------------------------------
LOTTERY_FEEDS = {
    "bac": ("Xổ số Miền Bắc (XSMB)", "https://xskt.com.vn/rss-feed/mien-bac-xsmb.rss"),
    "trung": ("Xổ số Miền Trung (XSMT)", "https://xskt.com.vn/rss-feed/mien-trung-xsmt.rss"),
    "nam": ("Xổ số Miền Nam (XSMN)", "https://xskt.com.vn/rss-feed/mien-nam-xsmn.rss"),
}

LOTTERY_REGION_KEYWORDS = {
    "nam": (
        "mien nam", "xsmn", "tp hcm", "tphcm", "ho chi minh", "sai gon", "hcm",
        "can tho", "dong nai", "binh duong", "vung tau", "tay ninh", "an giang",
        "long an", "tien giang", "ben tre", "vinh long", "tra vinh", "dong thap",
        "ca mau", "bac lieu", "soc trang", "kien giang", "hau giang", "binh phuoc",
        "binh thuan", "lam dong", "da lat",
    ),
    "trung": (
        "mien trung", "xsmt", "da nang", "hue", "thua thien", "quang nam", "quang ngai",
        "binh dinh", "phu yen", "khanh hoa", "nha trang", "gia lai", "dak lak",
        "dak nong", "kon tum", "quang binh", "quang tri", "ninh thuan", "quy nhon",
    ),
    "bac": (
        "mien bac", "xsmb", "ha noi", "hai phong", "quang ninh", "bac ninh",
        "nam dinh", "thai binh", "hai duong", "hung yen", "vinh phuc",
    ),
}


async def tool_lottery_result(region: str = "miền bắc") -> str:
    r_norm = _norm_vi(region or "miền bắc")
    chosen_key = "bac"
    for key in ("nam", "trung", "bac"):
        if any(kw in r_norm for kw in LOTTERY_REGION_KEYWORDS[key]):
            chosen_key = key
            break
    label, url = LOTTERY_FEEDS[chosen_key]

    cache_key = f"lottery:{label}"
    cached = _get_cached(cache_key, ttl_sec=600)
    if cached:
        return cached

    async with httpx.AsyncClient(timeout=8.0, headers=BROWSER_HEADERS, follow_redirects=True) as client:
        r = await client.get(url)
        root = ET.fromstring(r.text)
        it = root.find(".//item")
        if it is None:
            return f"Chưa có dữ liệu {label}."
        title = (it.findtext("title") or "").strip()
        desc = (it.findtext("description") or "").strip()
        return _set_cached(cache_key, f"{title}\n{desc}")


async def tool_lunar_calendar(solar_date: str = "") -> str:
    target = None
    if solar_date and solar_date.strip():
        s = solar_date.strip()
        m_iso = re.search(r"\b(\d{4})[/\-.](\d{1,2})[/\-.](\d{1,2})\b", s)
        if m_iso:
            yy, mm, dd = int(m_iso.group(1)), int(m_iso.group(2)), int(m_iso.group(3))
            try:
                target = date(yy, mm, dd)
            except ValueError:
                target = None
        else:
            m = re.search(r"\b(\d{1,2})[/\-.](\d{1,2})(?:[/\-.](\d{4}))?\b", s)
            if m:
                dd, mm = int(m.group(1)), int(m.group(2))
                yy = int(m.group(3)) if m.group(3) else datetime.now(VN_TZ).year
                try:
                    target = date(yy, mm, dd)
                except ValueError:
                    target = None
    return format_lunar_info(target)


# ---------------------------------------------------------------------------
# 16, 17, 18. LICENSE PLATE, PHONE AREA CODE & PHONE CARRIER LOOKUP (63 PROVINCES)
# ---------------------------------------------------------------------------
VN_PROVINCE_DATA = [
    # (Province Name, Plate Codes, Landline Area Code)
    ("Cao Bằng", ["11"], "0206"),
    ("Lạng Sơn", ["12"], "0205"),
    ("Quảng Ninh", ["14"], "0203"),
    ("Hải Phòng", ["15", "16"], "0225"),
    ("Thái Bình", ["17"], "0227"),
    ("Nam Định", ["18"], "0228"),
    ("Phú Thọ", ["19"], "0210"),
    ("Thái Nguyên", ["20"], "0208"),
    ("Yên Bái", ["21"], "0216"),
    ("Tuyên Quang", ["22"], "0207"),
    ("Hà Giang", ["23"], "0219"),
    ("Lào Cai", ["24"], "0214"),
    ("Lai Châu", ["25"], "0213"),
    ("Sơn La", ["26"], "0212"),
    ("Điện Biên", ["27"], "0215"),
    ("Hòa Bình", ["28"], "0218"),
    ("Hà Nội", ["29", "30", "31", "32", "33", "40"], "024"),
    ("Hải Dương", ["34"], "0220"),
    ("Ninh Bình", ["35"], "0229"),
    ("Thanh Hóa", ["36"], "0237"),
    ("Nghệ An", ["37"], "0238"),
    ("Hà Tĩnh", ["38"], "0239"),
    ("Đồng Nai", ["39", "60"], "0251"),
    ("TP. Hồ Chí Minh", ["41", "50", "51", "52", "53", "54", "55", "56", "57", "58", "59"], "028"),
    ("Đà Nẵng", ["43"], "0236"),
    ("Đắk Lắk", ["47"], "0262"),
    ("Đắk Nông", ["48"], "0261"),
    ("Lâm Đồng", ["49"], "0263"),
    ("Bình Dương", ["61"], "0274"),
    ("Long An", ["62"], "0272"),
    ("Tiền Giang", ["63"], "0273"),
    ("Vĩnh Long", ["64"], "0270"),
    ("Cần Thơ", ["65"], "0292"),
    ("Đồng Tháp", ["66"], "0277"),
    ("An Giang", ["67"], "0296"),
    ("Kiên Giang", ["68"], "0297"),
    ("Cà Mau", ["69"], "0290"),
    ("Tây Ninh", ["70"], "0276"),
    ("Bến Tre", ["71"], "0275"),
    ("Bà Rịa - Vũng Tàu", ["72"], "0254"),
    ("Quảng Bình", ["73"], "0232"),
    ("Quảng Trị", ["74"], "0233"),
    ("Thừa Thiên Huế", ["75"], "0234"),
    ("Quảng Ngãi", ["76"], "0255"),
    ("Bình Định", ["77"], "0256"),
    ("Phú Yên", ["78"], "0257"),
    ("Khánh Hòa", ["79"], "0258"),
    ("Gia Lai", ["81"], "0269"),
    ("Kon Tum", ["82"], "0260"),
    ("Sóc Trăng", ["83"], "0299"),
    ("Trà Vinh", ["84"], "0294"),
    ("Ninh Thuận", ["85"], "0259"),
    ("Bình Thuận", ["86"], "0252"),
    ("Vĩnh Phúc", ["88"], "0211"),
    ("Hưng Yên", ["89"], "0221"),
    ("Hà Nam", ["90"], "0226"),
    ("Quảng Nam", ["92"], "0235"),
    ("Bình Phước", ["93"], "0271"),
    ("Bạc Liêu", ["94"], "0291"),
    ("Hậu Giang", ["95"], "0293"),
    ("Bắc Kạn", ["97"], "0209"),
    ("Bắc Giang", ["98"], "0204"),
    ("Bắc Ninh", ["99"], "0222"),
]

INTL_CALLING_CODES = {
    "84": "Việt Nam (+84)", "1": "Mỹ / Canada (+1)", "81": "Nhật Bản (+81)", "82": "Hàn Quốc (+82)",
    "86": "Trung Quốc (+86)", "886": "Đài Loan (+886)", "65": "Singapore (+65)", "66": "Thái Lan (+66)",
    "44": "Vương quốc Anh (+44)", "33": "Pháp (+33)", "49": "Đức (+49)", "61": "Úc (+61)", "7": "Nga (+7)",
}


async def tool_license_plate(query: str) -> str:
    q = (query or "").strip()
    if not q:
        return "Vui lòng nhập số biển số xe (ví dụ: '29', '51', '99') hoặc tên tỉnh thành cần tra cứu."

    m_num = re.search(r"\b(\d{2})\b", q)
    if m_num:
        code = m_num.group(1)
        if code == "80":
            return "Biển số 80: Cấp cho các cơ quan Trung ương, Bộ ngoại giao, tổ chức quốc tế (Cục CSGT quản lý)."
        for prov, codes, area in VN_PROVINCE_DATA:
            if code in codes:
                return f"Biển số xe {code} thuộc tỉnh/thành phố: {prov} (Các đầu biển của {prov}: {', '.join(codes)} | Mã vùng điện thoại bàn: {area})."
        return f"Mã số '{code}' hiện không thuộc biển số tỉnh/thành phố nào tại Việt Nam."

    q_norm = _norm_vi(q)
    if "sai gon" in q_norm or "tphcm" in q_norm:
        q_norm = "ho chi minh"
    for prov, codes, area in VN_PROVINCE_DATA:
        if _norm_vi(prov) in q_norm or q_norm in _norm_vi(prov):
            return f"Tỉnh/thành phố {prov} sử dụng biển số xe: {', '.join(codes)} (Mã vùng cố định: {area})."
    return f"Không tìm thấy thông tin biển số xe cho '{q}'."


async def tool_phone_area_code(query: str) -> str:
    q = (query or "").strip()
    if not q:
        return "Vui lòng cung cấp mã vùng (ví dụ: '024', '028', '+81') hoặc tên tỉnh thành / quốc gia."

    digits = re.sub(r"[^\d]", "", q)
    if q.startswith("+") or q.startswith("00"):
        d_clean = digits.lstrip("0")
        if d_clean in INTL_CALLING_CODES:
            return f"Mã điện thoại quốc tế +{d_clean} thuộc về: {INTL_CALLING_CODES[d_clean]}."

    if digits.startswith("02") or digits.startswith("2"):
        d_vn = digits if digits.startswith("0") else "0" + digits
        for prov, plates, area in VN_PROVINCE_DATA:
            if d_vn.startswith(area):
                return f"Mã vùng điện thoại cố định {area} thuộc tỉnh/thành phố: {prov} (Biển số xe: {', '.join(plates)})."

    if digits in INTL_CALLING_CODES:
        return f"Mã điện thoại quốc tế +{digits} thuộc về: {INTL_CALLING_CODES[digits]}."

    q_norm = _norm_vi(q)
    for prov, plates, area in VN_PROVINCE_DATA:
        if _norm_vi(prov) in q_norm or q_norm in _norm_vi(prov):
            return f"Mã vùng điện thoại cố định của {prov} là: {area} (Quốc tế gọi vào: +84 {area[1:]})."
    for code, country in INTL_CALLING_CODES.items():
        if q_norm in _norm_vi(country):
            return f"Mã vùng điện thoại quốc tế: {country}."
    return f"Không tìm thấy mã vùng điện thoại cho '{q}'."


MOBILE_PREFIXES = {
    "Viettel": ("086", "096", "097", "098", "032", "033", "034", "035", "036", "037", "038", "039"),
    "VinaPhone": ("088", "091", "094", "081", "082", "083", "084", "085"),
    "MobiFone": ("089", "090", "093", "070", "076", "077", "078", "079"),
    "Vietnamobile": ("092", "052", "056", "058"),
    "Wintel (Masan)": ("055",),
    "Gmobile": ("099", "059"),
    "Itelecom": ("087",),
}

EMERGENCY_NUMBERS = {
    "111": "Tổng đài Quốc gia bảo vệ trẻ em (miễn phí 24/7)",
    "112": "Tổng đài yêu cầu trợ giúp & tìm kiếm cứu nạn khẩn cấp toàn quốc",
    "113": "Cảnh sát phản ứng nhanh (An ninh trật tự)",
    "114": "Cảnh sát Phòng cháy chữa cháy & Cứu nạn cứu hộ",
    "115": "Cấp cứu Y tế khẩn cấp",
    "18001090": "Tổng đài CSKH MobiFone",
    "18001091": "Tổng đài CSKH VinaPhone",
    "18008098": "Tổng đài CSKH Viettel",
    "19009095": "Đường dây nóng Bộ Y tế",
}


async def tool_phone_lookup(phone: str) -> str:
    raw = (phone or "").strip()
    digits = re.sub(r"[^\d]", "", raw)
    if digits.startswith("84") and len(digits) >= 11:
        digits = "0" + digits[2:]

    if digits in EMERGENCY_NUMBERS:
        return f"Số {digits}: {EMERGENCY_NUMBERS[digits]}."

    if len(digits) >= 3:
        p3 = digits[:3]
        for carrier, prefixes in MOBILE_PREFIXES.items():
            if p3 in prefixes:
                return f"Đầu số {p3} (số {raw}) thuộc nhà mạng di động: {carrier} tại Việt Nam."
        for prov, _, area in VN_PROVINCE_DATA:
            if digits.startswith(area):
                return f"Số {raw} là số điện thoại bàn cố định thuộc tỉnh/thành phố: {prov} (Mã vùng {area})."
        if digits.startswith("1900") or digits.startswith("1800"):
            kind = "miễn phí cước gọi" if digits.startswith("1800") else "tính cước dịch vụ"
            return f"Số {raw} là đầu số tổng đài dịch vụ / chăm sóc khách hàng tại Việt Nam ({kind})."

    q_norm = _norm_vi(raw)
    for carrier, prefixes in MOBILE_PREFIXES.items():
        if _norm_vi(carrier).split()[0] in q_norm:
            return f"Các đầu số di động của nhà mạng {carrier}: {', '.join(prefixes)}."

    return f"Không nhận diện được nhà mạng cho đầu số '{raw}'. Vui lòng nhập đầu số di động 3 chữ số (ví dụ 098, 091, 090) hoặc số điện thoại đầy đủ."


# ---------------------------------------------------------------------------
# 20. REALTIME INFO (WIKIPEDIA + GOOGLE NEWS)
# ---------------------------------------------------------------------------
async def tool_realtime_info(query: str) -> str:
    q = (query or "").strip()
    if not q:
        return "Vui lòng cung cấp từ khóa cần tra cứu."

    snippets = []
    async with httpx.AsyncClient(timeout=8.0, headers=WIKI_HEADERS, follow_redirects=True) as client:
        try:
            rw = await client.get(
                "https://vi.wikipedia.org/w/api.php",
                params={"action": "query", "list": "search", "srsearch": q, "format": "json", "srlimit": 2},
            )
            hits = (rw.json() or {}).get("query", {}).get("search", [])
            if hits:
                top_title = hits[0]["title"]
                rs = await client.get(f"https://vi.wikipedia.org/api/rest_v1/page/summary/{httpx.URL(top_title)}")
                if rs.status_code == 200 and (rs.json() or {}).get("extract"):
                    snippets.append(f"[Wikipedia - {top_title}]: {rs.json()['extract']}")
                else:
                    clean_snip = BeautifulSoup(hits[0].get("snippet", ""), "html.parser").get_text(" ", strip=True)
                    snippets.append(f"[Wikipedia - {top_title}]: {clean_snip}")
        except Exception:
            pass

        try:
            rn = await client.get(
                "https://news.google.com/rss/search",
                params={"q": q, "hl": "vi", "gl": "VN", "ceid": "VN:vi"},
            )
            if rn.status_code == 200:
                root = ET.fromstring(rn.text)
                news_items = [it.findtext("title") for it in root.findall(".//item")[:4] if it.findtext("title")]
                if news_items:
                    snippets.append("[Tin tức liên quan mới nhất]:\n" + "\n".join(f"• {t}" for t in news_items))
        except Exception:
            pass

    return "\n\n".join(snippets) if snippets else f"Không tìm thấy thông tin chi tiết cho '{q}'."


# ---------------------------------------------------------------------------
# 21. VIETNAMESE POETRY (THI VIEN + WIKISOURCE)
# ---------------------------------------------------------------------------
_NON_POEM_PREFIXES = (
    "nghi quyet", "luat ", "thong tu", "quyet dinh", "sac lenh", "hien phap",
    "nghi dinh", "phap lenh", "chi thi", "tuyen ngon", "hiep dinh",
)

_WIKISOURCE_FIRST_POEMS = {
    "truyen kieu", "doan truong tan thanh", "chinh phu ngam", "luc van tien", "banh troi nuoc",
}


def _extract_lines_from_html_block(el) -> list[str]:
    for tag in el.select("style, script, sup, .reference, .noprint, .mw-editsection"):
        tag.decompose()
    for br in el.find_all("br"):
        br.replace_with("\n")
    lines = []
    for ln in el.get_text(" ", strip=False).splitlines():
        s = re.sub(r"\[\d+\]", "", ln)
        s = re.sub(r"\s+", " ", s).strip()
        if s and not s.startswith("↑") and not s.startswith("["):
            lines.append(s)
    return lines


async def _fetch_poem_from_thivien(client: httpx.AsyncClient, clean_q: str, q_norm: str) -> str | None:
    try:
        r = await client.get(
            "https://www.thivien.net/search-poem.php",
            params={"Title": clean_q, "Country": "2", "Sort": "Views", "SortOrder": "desc"},
            headers=BROWSER_HEADERS,
        )
        if r.status_code != 200:
            return None
        soup = BeautifulSoup(r.text, "html.parser")
        candidates = []
        for idx, a in enumerate(soup.select(".list-item-header a")):
            title = a.get_text(" ", strip=True)
            href = a.get("href") or ""
            if not href or "poem-" not in href:
                continue
            t_norm = _norm_vi(title)
            if t_norm == q_norm:
                rank = 0
            elif t_norm.startswith(q_norm + " ") or q_norm in t_norm:
                rank = 1
            else:
                q_tokens = set(q_norm.split())
                if q_tokens and q_tokens.issubset(set(t_norm.split())):
                    rank = 2
                else:
                    continue
            candidates.append((rank, idx, title, href))

        candidates.sort(key=lambda x: (x[0], x[1]))
        for _, _, title, href in candidates[:3]:
            url = href if href.startswith("http") else "https://www.thivien.net" + href
            r2 = await client.get(url, headers=BROWSER_HEADERS)
            if r2.status_code != 200:
                continue
            s2 = BeautifulSoup(r2.text, "html.parser")
            author_el = s2.select_one(".poem-view-header .small a, .page-header a[href*='author-']")
            author = author_el.get_text(" ", strip=True) if author_el else ""
            poem_blocks = s2.select(".poem-content")
            lines: list[str] = []
            for blk in poem_blocks[:2]:
                blk_lines = _extract_lines_from_html_block(blk)
                if blk_lines:
                    has_han = any("\u4e00" <= ch <= "\u9fff" for ch in " ".join(blk_lines[:2]))
                    if has_han and len(poem_blocks) > 1:
                        continue
                    lines = blk_lines
                    break
            if not lines and poem_blocks:
                lines = _extract_lines_from_html_block(poem_blocks[0])
            if len(lines) >= 4:
                header = f"Nguyên văn bài thơ {title}" + (f" ({author})" if author else "")
                return f"{header}:\n" + "\n".join(lines[:28])
    except Exception:
        return None
    return None


async def _fetch_poem_from_wikisource(client: httpx.AsyncClient, clean_q: str, q_norm: str) -> str | None:
    try:
        r = await client.get(
            "https://vi.wikisource.org/w/api.php",
            params={"action": "query", "list": "search", "srsearch": f'intitle:"{clean_q}"', "format": "json", "srlimit": 6},
            headers=WIKI_HEADERS,
        )
        hits = (r.json() or {}).get("query", {}).get("search", [])
        if not hits:
            r = await client.get(
                "https://vi.wikisource.org/w/api.php",
                params={"action": "query", "list": "search", "srsearch": clean_q, "format": "json", "srlimit": 6},
                headers=WIKI_HEADERS,
            )
            hits = (r.json() or {}).get("query", {}).get("search", [])

        q_tokens = set(q_norm.split())
        scored = []
        for idx, hit in enumerate(hits):
            title = hit.get("title", "")
            t_norm = _norm_vi(title)
            if any(t_norm.startswith(p) for p in _NON_POEM_PREFIXES):
                continue
            if any(bad in t_norm for bad in ("chu nom", "chu han", "han tu", "ban nom")):
                continue
            t_base = _norm_vi(re.sub(r"\([^)]*\)", "", title))
            if t_norm == q_norm:
                rank = 0
            elif t_base == q_norm:
                rank = 1
            elif q_norm in t_norm:
                rank = 2
            elif q_tokens and q_tokens.issubset(set(t_norm.split())):
                rank = 3
            else:
                continue
            scored.append((rank, len(t_norm), idx, title))

        scored.sort(key=lambda x: (x[0], x[1], x[2]))
        pages_to_try = [clean_q] + [t for _, _, _, t in scored[:4] if t.lower() != clean_q.lower()]

        visited = set()
        while pages_to_try:
            title = pages_to_try.pop(0)
            if title in visited:
                continue
            visited.add(title)
            r2 = await client.get(
                "https://vi.wikisource.org/w/api.php",
                params={"action": "parse", "page": title, "prop": "text", "redirects": "1", "format": "json"},
                headers=WIKI_HEADERS,
            )
            html = ((r2.json() or {}).get("parse", {}).get("text", {}) or {}).get("*", "")
            if not html:
                continue
            soup = BeautifulSoup(html, "html.parser")
            plain = soup.get_text(" ", strip=True).lower()
            if "có thể là:" in plain or soup.select_one(".disambig"):
                for a in soup.select(".mw-parser-output ul li a[title]"):
                    sub_t = a.get("title", "")
                    if sub_t and "Tác giả:" not in sub_t and sub_t not in visited:
                        pages_to_try.insert(0, sub_t)
                        break
                continue

            for tag in soup.select(".ws-header, .headertemplate, .footertemplate, .mw-editsection, table, style, script, .noprint, sup, .reference"):
                tag.decompose()
            poem_el = soup.select_one(".poem")
            if poem_el is not None:
                lines = _extract_lines_from_html_block(poem_el)
            else:
                lines = _extract_lines_from_html_block(soup)
                if lines and (sum(len(ln) for ln in lines[:12]) / min(12, len(lines))) > 75:
                    continue
            if len(lines) >= 4:
                return f"Nguyên văn bài thơ {title}:\n" + "\n".join(lines[:28])
    except Exception:
        return None
    return None


async def tool_read_vietnamese_poem(poem_name: str) -> str:
    clean_q = re.sub(r"(?i)\b(đọc|ngâm|bài thơ|thơ|của|cho mình nghe|cho tôi nghe)\b", "", poem_name or "").strip()
    if not clean_q:
        clean_q = (poem_name or "").strip()
    q_norm = _norm_vi(clean_q)
    if not q_norm:
        return "Vui lòng cho biết tên bài thơ cần đọc."

    cache_key = f"poem:{q_norm}"
    cached = _get_cached(cache_key, ttl_sec=3600)
    if cached:
        return cached

    async with httpx.AsyncClient(timeout=10.0, follow_redirects=True) as client:
        if q_norm in _WIKISOURCE_FIRST_POEMS:
            res = await _fetch_poem_from_wikisource(client, clean_q, q_norm) or await _fetch_poem_from_thivien(client, clean_q, q_norm)
        else:
            res = await _fetch_poem_from_thivien(client, clean_q, q_norm) or await _fetch_poem_from_wikisource(client, clean_q, q_norm)
        if res:
            return _set_cached(cache_key, res)

    return f"Không tìm thấy nguyên văn bài thơ '{clean_q}'."


# ---------------------------------------------------------------------------
# MCP SCHEMA & DISPATCHER (21 TOOLS)
# ---------------------------------------------------------------------------
def build_mcp_tools_schema() -> list[dict[str, Any]]:
    return [
        {
            "name": "air_quality_aqi",
            "description": "Tra cứu chỉ số chất lượng không khí AQI, nồng độ bụi mịn PM2.5, PM10, tia UV và khuyến cáo sức khỏe tại các tỉnh thành Việt Nam hoặc quốc tế.",
            "inputSchema": {
                "type": "object",
                "properties": {"location": {"type": "string", "description": "Tên tỉnh/thành phố (ví dụ: 'Hà Nội', 'TP. Hồ Chí Minh', 'Đà Nẵng')."}},
            },
        },
        {
            "name": "bank_interest_rates",
            "description": "Tra cứu bảng lãi suất gửi tiết kiệm mới nhất của các ngân hàng tại Việt Nam (Vietcombank, BIDV, Agribank, VietinBank, MB, Techcombank, ACB, VPBank...).",
            "inputSchema": {
                "type": "object",
                "properties": {"bank": {"type": "string", "description": "Tên ngân hàng cụ thể hoặc 'all' để xem bảng so sánh các ngân hàng lớn."}},
            },
        },
        {
            "name": "commodity_prices",
            "description": "Tra cứu giá hàng hóa & nông sản hôm nay: giá cà phê (Robusta, Arabica, Tây Nguyên), hồ tiêu, dầu thô WTI/Brent, vàng và bạc quốc tế.",
            "inputSchema": {
                "type": "object",
                "properties": {"item": {"type": "string", "description": "Mặt hàng cần xem ('cà phê', 'dầu thô', 'bạc' hoặc 'all')."}},
            },
        },
        {
            "name": "crypto_fear_greed",
            "description": "Xem chỉ số Tâm lý Thị trường Tiền điện tử (Crypto Fear & Greed Index) hôm nay (từ 0 Sợ hãi tột độ đến 100 Tham lam tột độ).",
            "inputSchema": {"type": "object", "properties": {}},
        },
        {
            "name": "crypto_price",
            "description": "Tra cứu giá tiền điện tử thời gian thực sang USD & VNĐ kèm biến động 24h (BTC, ETH, BNB, SOL, XRP, DOGE, TON, ADA, TRX).",
            "inputSchema": {
                "type": "object",
                "properties": {"symbol": {"type": "string", "description": "Mã coin ('BTC', 'ETH', 'SOL', 'BNB', 'DOGE' hoặc 'ALL')."}},
            },
        },
        {
            "name": "currency_converter",
            "description": "Quy đổi chính xác số tiền giữa VNĐ và các ngoại tệ (USD, EUR, JPY, KRW, GBP, AUD, SGD, CNY, THB...) theo tỷ giá Vietcombank.",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "amount": {"type": "number", "description": "Số tiền cần đổi (ví dụ: 100, 5000000)."},
                    "from_currency": {"type": "string", "description": "Mã tiền gốc (ví dụ: 'USD', 'JPY', 'VND')."},
                    "to_currency": {"type": "string", "description": "Mã tiền đích (ví dụ: 'VND', 'USD', 'KRW')."},
                },
                "required": ["amount", "from_currency", "to_currency"],
            },
        },
        {
            "name": "financial_news",
            "description": "Đọc tin tức tài chính, chứng khoán, ngân hàng, vĩ mô và bất động sản mới nhất tại Việt Nam.",
            "inputSchema": {
                "type": "object",
                "properties": {"topic": {"type": "string", "description": "Chủ đề tài chính cụ thể (ví dụ: 'chứng khoán', 'bất động sản', hoặc để trống)."}},
            },
        },
        {
            "name": "forex_rate",
            "description": "Tra cứu bảng tỷ giá ngoại tệ ngân hàng Vietcombank hôm nay (USD, EUR, JPY, KRW, GBP, AUD, SGD, CNY, THB...).",
            "inputSchema": {
                "type": "object",
                "properties": {"currency": {"type": "string", "description": "Mã ngoại tệ ('USD', 'JPY', 'EUR', 'KRW' hoặc 'ALL')."}},
            },
        },
        {
            "name": "gas_price",
            "description": "Tra cứu bảng giá bán lẻ xăng dầu Petrolimex mới nhất hôm nay tại Việt Nam (Xăng RON 95, E5 RON 92, Dầu Diesel Vùng 1 & Vùng 2).",
            "inputSchema": {"type": "object", "properties": {}},
        },
        {
            "name": "global_indices",
            "description": "Tra cứu chỉ số chứng khoán Việt Nam (VN-Index, VN30, HNX-Index) và chứng khoán thế giới (Dow Jones, S&P 500, Nasdaq, Nikkei 225, Hang Seng).",
            "inputSchema": {
                "type": "object",
                "properties": {"market": {"type": "string", "description": "'vn' để xem VN-Index, 'us' xem Mỹ, hoặc 'all' xem tất cả."}},
            },
        },
        {
            "name": "gold_price",
            "description": "Tra cứu bảng giá vàng hôm nay tại Việt Nam (vàng miếng SJC, vàng nhẫn 9999, DOJI, PNJ, Bảo Tín Minh Châu, Phú Quý, Mi Hồng) và giá vàng thế giới.",
            "inputSchema": {
                "type": "object",
                "properties": {"brand": {"type": "string", "description": "Thương hiệu vàng ('SJC', 'DOJI', 'PNJ', 'BTMC', 'Mi Hồng', 'vàng nhẫn' hoặc 'all')."}},
            },
        },
        {
            "name": "license_plate",
            "description": "Tra cứu biển số xe 63 tỉnh thành Việt Nam (tra từ số biển như '29', '51', '99' ra tên tỉnh, hoặc từ tên tỉnh ra biển số).",
            "inputSchema": {
                "type": "object",
                "properties": {"query": {"type": "string", "description": "Số biển kiểm soát (ví dụ '30', '99') hoặc tên tỉnh/thành phố (ví dụ 'Bắc Ninh', 'Đà Nẵng')."}},
                "required": ["query"],
            },
        },
        {
            "name": "lottery_result",
            "description": "Tra cứu kết quả Xổ số Kiến thiết 3 miền mới nhất (Miền Bắc XSMB, Miền Trung XSMT, Miền Nam XSMN).",
            "inputSchema": {
                "type": "object",
                "properties": {"region": {"type": "string", "description": "Miền hoặc tỉnh thành ('miền bắc', 'miền trung', 'miền nam', 'tp hcm', 'đà nẵng')."}},
            },
        },
        {
            "name": "lunar_calendar",
            "description": "Xem lịch Âm Việt Nam hôm nay hoặc ngày bất kỳ, Can Chi, Giờ Hoàng Đạo và đếm ngược đến Tết Nguyên Đán.",
            "inputSchema": {
                "type": "object",
                "properties": {"solar_date": {"type": "string", "description": "Ngày dương lịch DD/MM/YYYY hoặc YYYY-MM-DD (để trống nếu hỏi hôm nay)."}},
            },
        },
        {
            "name": "news_headlines",
            "description": "Đọc tin tức thời sự nóng mới nhất trong ngày tại Việt Nam từ báo VnExpress theo 14 chuyên mục.",
            "inputSchema": {
                "type": "object",
                "properties": {"topic": {"type": "string", "description": "Chuyên mục: 'mới nhất', 'thời sự', 'kinh doanh', 'công nghệ', 'thế giới', 'thể thao', 'giải trí', 'sức khỏe', 'giáo dục', 'pháp luật', 'du lịch', 'xe'."}},
            },
        },
        {
            "name": "phone_area_code",
            "description": "Tra cứu mã vùng điện thoại cố định 63 tỉnh thành Việt Nam (024, 028...) và mã vùng điện thoại quốc tế (+84, +81, +82, +1...).",
            "inputSchema": {
                "type": "object",
                "properties": {"query": {"type": "string", "description": "Mã vùng ('024', '+81') hoặc tên tỉnh thành / quốc gia ('Hà Nội', 'Nhật Bản')."}},
                "required": ["query"],
            },
        },
        {
            "name": "phone_lookup",
            "description": "Tra cứu đầu số nhà mạng di động Việt Nam (Viettel, VinaPhone, MobiFone, Vietnamobile, Wintel) và các số tổng đài khẩn cấp (113, 114, 115...).",
            "inputSchema": {
                "type": "object",
                "properties": {"phone": {"type": "string", "description": "Số điện thoại, đầu số (ví dụ '098', '091', '114') hoặc tên nhà mạng."}},
                "required": ["phone"],
            },
        },
        {
            "name": "realtime_info",
            "description": "Tra cứu thông tin bách khoa Wikipedia Tiếng Việt và tin tức thời gian thực Google News về nhân vật, ca khúc, lịch sử, địa danh, sự kiện.",
            "inputSchema": {
                "type": "object",
                "properties": {"query": {"type": "string", "description": "Từ khóa cần tra cứu."}},
                "required": ["query"],
            },
        },
        {
            "name": "sports_score",
            "description": "Tra cứu kết quả trận đấu, tỉ số bóng đá (Việt Nam, Ngoại hạng Anh, Cúp C1...) và tin thể thao mới nhất.",
            "inputSchema": {
                "type": "object",
                "properties": {"query": {"type": "string", "description": "Giải đấu, đội bóng hoặc môn thể thao (ví dụ: 'bóng đá Việt Nam', 'Ngoại hạng Anh')."}},
            },
        },
        {
            "name": "weather",
            "description": "Xem thời tiết hiện tại và dự báo 3 ngày (nhiệt độ, độ ẩm, khả năng mưa) tại 63 tỉnh thành Việt Nam hoặc thế giới. Khi nhận kết quả, hãy gọi thêm self.screen.set_face theo biểu cảm thời tiết gợi ý để màn hình OLED của robot hiện mặt nắng/mưa/mây tương ứng.",
            "inputSchema": {
                "type": "object",
                "properties": {"location": {"type": "string", "description": "Tên tỉnh/thành phố (ví dụ: 'Hà Nội', 'TP. Hồ Chí Minh', 'Đà Lạt')."}},
            },
        },
        {
            "name": "read_vietnamese_poem",
            "description": "Tìm và đọc chính xác nguyên văn các bài thơ Việt Nam (như Sóng, Tây Tiến, Việt Bắc, Bếp Lửa, Qua Đèo Ngang, Đồng Chí, Lượm, Truyện Kiều...).",
            "inputSchema": {
                "type": "object",
                "properties": {"poem_name": {"type": "string", "description": "Tên bài thơ cần đọc."}},
                "required": ["poem_name"],
            },
        },
    ]


async def execute_mcp_tool(name: str, arguments: dict[str, Any] | None = None) -> str:
    args = arguments or {}
    # Canonical 21 tools + backward-compatible aliases
    if name == "air_quality_aqi":
        return await tool_air_quality_aqi(args.get("location", "Hà Nội"))
    if name == "bank_interest_rates":
        return await tool_bank_interest_rates(args.get("bank", "all"))
    if name == "commodity_prices":
        return await tool_commodity_prices(args.get("item", "all"))
    if name == "crypto_fear_greed":
        return await tool_crypto_fear_greed()
    if name == "crypto_price":
        return await tool_crypto_price(args.get("symbol", "BTC"))
    if name == "currency_converter":
        return await tool_currency_converter(
            args.get("amount", 100),
            args.get("from_currency", "USD"),
            args.get("to_currency", "VND"),
        )
    if name == "financial_news":
        return await tool_financial_news(args.get("topic", ""))
    if name in ("forex_rate", "get_exchange_rate"):
        return await tool_forex_rate(args.get("currency", "USD"))
    if name in ("gas_price", "get_fuel_price"):
        return await tool_gas_price()
    if name == "global_indices":
        return await tool_global_indices(args.get("market", "all"))
    if name in ("gold_price", "get_gold_price"):
        return await tool_gold_price(args.get("brand", "all"))
    if name == "license_plate":
        return await tool_license_plate(args.get("query", ""))
    if name in ("lottery_result", "get_lottery_result"):
        return await tool_lottery_result(args.get("region", "miền bắc"))
    if name in ("lunar_calendar", "get_lunar_calendar"):
        return await tool_lunar_calendar(args.get("solar_date", ""))
    if name in ("news_headlines", "get_vn_news"):
        return await tool_news_headlines(args.get("topic", "mới nhất"))
    if name == "phone_area_code":
        return await tool_phone_area_code(args.get("query", ""))
    if name == "phone_lookup":
        return await tool_phone_lookup(args.get("phone", ""))
    if name in ("realtime_info", "search_knowledge_vn"):
        return await tool_realtime_info(args.get("query", ""))
    if name == "sports_score":
        return await tool_sports_score(args.get("query", "bóng đá"))
    if name in ("weather", "get_vn_weather"):
        return await tool_weather(args.get("location", "Hà Nội"))
    if name == "read_vietnamese_poem":
        return await tool_read_vietnamese_poem(args.get("poem_name", ""))
    raise ValueError(f"Unknown tool: {name}")
