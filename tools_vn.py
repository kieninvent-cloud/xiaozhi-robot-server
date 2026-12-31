"""
Kho 28 Công Cụ MCP Thực Tế Cho Robot AI XiaoZhi Tại Việt Nam:
 1. air_quality_aqi          : Chỉ số chất lượng không khí AQI, bụi mịn PM2.5, PM10, UV
 2. bank_interest_rates      : Lãi suất gửi tiết kiệm các ngân hàng Việt Nam mới nhất
 3. commodity_prices         : Giá hàng hóa & nông sản (Cà phê, Vàng thế giới, Bạc, Dầu thô)
 4. crypto_fear_greed        : Chỉ số Tham lam & Sợ hãi thị trường Crypto hôm nay
 5. crypto_price             : Giá tiền điện tử thời gian thực (BTC, ETH, BNB, SOL, XRP, DOGE, TON...)
 6. currency_converter       : Quy đổi tiền tệ hai chiều chính xác (VNĐ <-> USD, JPY, KRW, EUR, CNY...)
 7. financial_news           : Tin tức tài chính, chứng khoán, ngân hàng, bất động sản
 8. forex_rate               : Tỷ giá ngoại tệ ngân hàng Vietcombank
 9. gas_price                : Giá xăng dầu bán lẻ Petrolimex (Vùng 1 & Vùng 2)
10. global_indices           : Chỉ số chứng khoán Việt Nam (VN-Index, VN30, HNX) & Thế giới
11. gold_price               : Giá vàng SJC, vàng nhẫn 9999, DOJI, PNJ, Bảo Tín Minh Châu, Phú Quý, Mi Hồng
12. license_plate            : Tra cứu biển số xe 63 tỉnh thành Việt Nam (2 chiều: số <-> tỉnh)
13. lottery_result           : Kết quả Xổ số Kiến thiết 3 miền (XSMB, XSMT, XSMN)
14. lunar_calendar           : Lịch Âm Việt Nam, Can Chi, Giờ Hoàng Đạo & đếm ngược Tết Nguyên Đán
15. news_headlines           : Điểm tin thời sự nóng VnExpress theo 14 chuyên mục
16. phone_area_code          : Mã vùng điện thoại cố định 63 tỉnh thành & mã điện thoại quốc tế
17. phone_lookup             : Tra cứu đầu số nhà mạng di động Việt Nam & tổng đài khẩn cấp
18. realtime_info            : Tra cứu bách khoa Wikipedia Tiếng Việt & tin tức Google News thời gian thực
19. sports_score             : Tin tức, kết quả & tỉ số bóng đá / thể thao mới nhất
20. weather                  : Thời tiết hiện tại & dự báo 3 ngày
21. read_vietnamese_poem     : Đọc nguyên văn thơ Việt Nam chính xác (Thi Viện & Wikisource)
22. google_wiki_search       : Tìm kiếm đa nguồn Wikipedia VI/EN + DuckDuckGo + Tin tức RSS
23. english_speaking_practice: Gia sư luyện nói tiếng Anh giao tiếp, IPA & sửa lỗi cho người Việt
24. kids_storytelling        : Kể chuyện cổ tích / ngụ ngôn cho bé theo độ tuổi
25. cooking_instructor       : Hướng dẫn nấu ăn món Việt & gợi ý món theo nguyên liệu sẵn có
26. driving_theory_600       : Ôn thi 600 câu lý thuyết lái xe Việt Nam (đủ 60 câu điểm liệt, sa hình, biển báo)
27. vn_games_quiz            : Chơi nối từ tiếng Việt, đố vui dân gian / đố mẹo và đố nhanh tính nhẩm cho bé & gia đình
"""

import asyncio
import random
import re
import time
import unicodedata
import urllib.parse
import xml.etree.ElementTree as ET
from datetime import date, datetime
from typing import Any

import httpx
from bs4 import BeautifulSoup

from driving_600_data import (
    CATEGORIES as DRIVING_CATEGORIES,
    EXAM_STRUCTURES as DRIVING_EXAM_STRUCTURES,
    QUESTIONS as DRIVING_QUESTIONS,
    QUICK_RULES as DRIVING_QUICK_RULES,
    get_questions_for_class as driving_questions_for_class,
    normalize_license_class as normalize_driving_class,
)
from lunar_vn import VN_TZ, format_lunar_info

BROWSER_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
}
WIKI_HEADERS = {
    "User-Agent": "XiaoZhiVN-MCPHub/3.0 (https://xiaozhi.me; contact@iot.vn)"
}

_CACHE: dict[str, tuple[float, str]] = {}
_PC_RELAY_HANDLER: Any = None
_SMART_HOME_HANDLER: Any = None


def register_pc_relay_handler(handler: Any) -> None:
    global _PC_RELAY_HANDLER
    _PC_RELAY_HANDLER = handler


def register_smart_home_handler(handler: Any) -> None:
    global _SMART_HOME_HANDLER
    _SMART_HOME_HANDLER = handler


def _get_cached(key: str, ttl_sec: int = 300) -> str | None:
    entry = _CACHE.get(key)
    if entry and (time.time() - entry[0]) < ttl_sec:
        return entry[1]
    return None


def _set_cached(key: str, val: str) -> str:
    _CACHE[key] = (time.time(), val)
    return val


def _norm_vi(text: Any) -> str:
    """Lowercase, strip Vietnamese accents, normalize đ/Đ/ð/Ð -> d, collapse spaces."""
    raw = str(text) if text is not None else ""
    s = raw.replace("đ", "d").replace("Đ", "d").replace("ð", "d").replace("Ð", "d")
    s = unicodedata.normalize("NFKD", s)
    s = "".join(ch for ch in s if not unicodedata.combining(ch))
    s = re.sub(r"[^\w\s]", " ", s.lower())
    return re.sub(r"\s+", " ", s).strip()


def _clean_display_vi(text: Any) -> str:
    raw = str(text) if text is not None else ""
    return raw.replace("\u00d0", "\u0110").replace("\u00f0", "\u0111")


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
async def _fetch_weather_metno(client: httpx.AsyncClient, city_name: str, lat: float, lon: float) -> str | None:
    """Nguon du phong mien phi 0d tu Co quan Khi tuong Na Uy (MET Norway) - rat on dinh tren Render."""
    try:
        r = await client.get(
            "https://api.met.no/weatherapi/locationforecast/2.0/compact",
            params={"lat": round(lat, 4), "lon": round(lon, 4)},
            headers={"User-Agent": "XiaoZhiRobotVN/1.0 (https://kieninvent-cloud.github.io)"},
        )
        if r.status_code != 200:
            return None
        ts = r.json().get("properties", {}).get("timeseries") or []
        if not ts:
            return None
        inst = ts[0].get("data", {}).get("instant", {}).get("details", {})
        if "air_temperature" not in inst:
            return None
        temp = round(float(inst["air_temperature"]), 1)
        hum = round(float(inst.get("relative_humidity", 0)))
        wind_kmh = round(float(inst.get("wind_speed", 0)) * 3.6, 1)
        sym = (
            ts[0].get("data", {}).get("next_1_hours", {}).get("summary", {}).get("symbol_code")
            or ts[0].get("data", {}).get("next_6_hours", {}).get("summary", {}).get("symbol_code")
            or ""
        )
        sym_low = sym.lower()
        if "thunder" in sym_low:
            desc = "có dông"
        elif "heavyrain" in sym_low:
            desc = "mưa to"
        elif "rain" in sym_low or "sleet" in sym_low:
            desc = "có mưa"
        elif "fog" in sym_low:
            desc = "có sương mù"
        elif "cloudy" in sym_low:
            desc = "trời nhiều mây"
        elif "fair" in sym_low or "partly" in sym_low:
            desc = "ít mây"
        elif "clear" in sym_low:
            desc = "trời quang"
        else:
            desc = "thời tiết ôn hòa"
        return (
            f"Thời tiết tại {city_name} hiện tại: {temp}°C ({desc}), "
            f"độ ẩm {hum}%, gió {wind_kmh} km/h."
        )
    except Exception:
        return None


async def _fetch_weather_wttr(client: httpx.AsyncClient, city_name: str, lat: float, lon: float) -> str | None:
    """Nguon du phong thu 2 mien phi 0d tu wttr.in."""
    try:
        r = await client.get(
            f"https://wttr.in/{lat:.4f},{lon:.4f}",
            params={"format": "j1"},
            headers={"User-Agent": "XiaoZhiRobotVN/1.0"},
        )
        if r.status_code != 200:
            return None
        data = r.json()
        cur_list = data.get("current_condition") or []
        if not cur_list:
            return None
        c = cur_list[0]
        if "temp_C" not in c:
            return None
        temp = c["temp_C"]
        feels = c.get("FeelsLikeC", temp)
        hum = c.get("humidity", "")
        wind = c.get("windspeedKmph", "")
        desc_en = (c.get("weatherDesc") or [{}])[0].get("value", "").lower()
        if "thunder" in desc_en:
            desc = "có dông"
        elif "rain" in desc_en or "drizzle" in desc_en or "shower" in desc_en:
            desc = "có mưa"
        elif "overcast" in desc_en or "cloudy" in desc_en:
            desc = "trời nhiều mây"
        elif "mist" in desc_en or "fog" in desc_en:
            desc = "có sương mù"
        elif "sunny" in desc_en or "clear" in desc_en:
            desc = "trời quang nắng"
        else:
            desc = desc_en or "nhiều mây"
        return (
            f"Thời tiết tại {city_name} hiện tại: {temp}°C ({desc}), cảm giác như {feels}°C, "
            f"độ ẩm {hum}%, gió {wind} km/h."
        )
    except Exception:
        return None


async def tool_weather(location: str = "Hà Nội") -> str:
    loc_clean = (location or "Hà Nội").strip()
    cache_key = f"weather:{_norm_vi(loc_clean)}"
    cached = _get_cached(cache_key, ttl_sec=300)
    if cached:
        return cached

    async with httpx.AsyncClient(timeout=8.0, follow_redirects=True) as client:
        city_name, lat, lon = await _resolve_coords(client, loc_clean)

        # Nguon 1: Open-Meteo (chi dung khi status 200 va co du lieu that, KHONG dung so mac dinh gia)
        try:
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
            if r.status_code == 200:
                data = r.json()
                cur = data.get("current") or {}
                if "temperature_2m" in cur:
                    daily = data.get("daily") or {}
                    temp = round(float(cur["temperature_2m"]), 1)
                    feels = round(float(cur.get("apparent_temperature", temp)), 1)
                    hum = round(float(cur.get("relative_humidity_2m", 0)))
                    wind = round(float(cur.get("wind_speed_10m", 0)), 1)
                    wcode = int(cur.get("weather_code", 1))
                    desc = WMO_VI.get(wcode, "trời mát mẻ")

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
                    )
                    return _set_cached(cache_key, res)
        except Exception:
            pass

        # Nguon 2: MET Norway (on dinh cao, khong bi rate-limit IP Render)
        res_met = await _fetch_weather_metno(client, city_name, lat, lon)
        if res_met:
            return _set_cached(cache_key, res_met)

        # Nguon 3: wttr.in
        res_wttr = await _fetch_weather_wttr(client, city_name, lat, lon)
        if res_wttr:
            return _set_cached(cache_key, res_wttr)

        return f"Hiện chưa lấy được dữ liệu thời tiết thực tế tại {city_name}, bạn thử hỏi lại sau ít phút nhé."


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
# 23. GOOGLE / WIKIPEDIA MULTI-SOURCE SEARCH
# ---------------------------------------------------------------------------
async def _fetch_wiki_summary(client: httpx.AsyncClient, lang: str, q: str) -> str | None:
    try:
        rw = await client.get(
            f"https://{lang}.wikipedia.org/w/api.php",
            params={"action": "query", "list": "search", "srsearch": q, "format": "json", "srlimit": 3},
            headers=WIKI_HEADERS,
            timeout=5.0,
        )
        if rw.status_code != 200:
            return None
        hits = ((rw.json() or {}).get("query") or {}).get("search") or []
        if not hits:
            return None

        best_non_disambig: str | None = None
        fallback_snippet_text: str | None = None
        for hit in hits[:2]:
            title = (hit.get("title") or "").strip()
            if not title:
                continue
            enc_title = urllib.parse.quote(title.replace(" ", "_"), safe="")
            rs = await client.get(
                f"https://{lang}.wikipedia.org/api/rest_v1/page/summary/{enc_title}",
                headers=WIKI_HEADERS,
                timeout=5.0,
            )
            if rs.status_code == 200:
                j = rs.json() or {}
                extract = re.sub(r"\s+", " ", (j.get("extract") or "")).strip()
                if extract:
                    if len(extract) > 450:
                        extract = extract[:447].rstrip() + "..."
                    formatted = f"[Wikipedia {lang.upper()} - {title}]: {extract}"
                    if j.get("type") != "disambiguation":
                        return formatted
                    if best_non_disambig is None:
                        best_non_disambig = formatted
            if fallback_snippet_text is None:
                snip = BeautifulSoup(hit.get("snippet", ""), "html.parser").get_text(" ", strip=True)
                if snip:
                    fallback_snippet_text = f"[Wikipedia {lang.upper()} - {title}]: {snip}"

        return best_non_disambig or fallback_snippet_text
    except Exception:
        return None


async def _fetch_ddg_ia(client: httpx.AsyncClient, q: str) -> str | None:
    try:
        r = await client.get(
            "https://api.duckduckgo.com/",
            params={"q": q, "format": "json", "no_html": "1", "skip_disambig": "1"},
            headers=BROWSER_HEADERS,
            timeout=4.5,
        )
        if r.status_code != 200:
            return None
        d = r.json() or {}
        ans = (d.get("Answer") or "").strip()
        abs_txt = (d.get("AbstractText") or "").strip()
        heading = (d.get("Heading") or "").strip()
        if abs_txt:
            if len(abs_txt) > 400:
                abs_txt = abs_txt[:397].rstrip() + "..."
            label = f"DuckDuckGo - {heading}" if heading else "DuckDuckGo"
            return f"[{label}]: {abs_txt}"
        if ans:
            return f"[DuckDuckGo]: {ans}"
        rel_items = []
        for item in (d.get("RelatedTopics") or [])[:4]:
            if isinstance(item, dict) and item.get("Text"):
                rel_items.append(item["Text"].strip())
                if len(rel_items) >= 2:
                    break
        if rel_items:
            return "[DuckDuckGo liên quan]: " + " | ".join(rel_items)
        return None
    except Exception:
        return None


async def _fetch_ddg_html(client: httpx.AsyncClient, q: str) -> str | None:
    try:
        r = await client.get(
            "https://html.duckduckgo.com/html/",
            params={"q": q},
            headers=BROWSER_HEADERS,
            timeout=5.0,
        )
        if r.status_code != 200:
            return None
        html_low = r.text.lower()
        if any(m in html_low for m in ("anomaly-modal", "bots use duckduckgo", "challenge-form", "cf-challenge")):
            return None
        soup = BeautifulSoup(r.text, "html.parser")
        rows = []
        for res in soup.select(".result")[:3]:
            a_el = res.select_one(".result__a")
            snip_el = res.select_one(".result__snippet")
            title = a_el.get_text(" ", strip=True) if a_el else ""
            snip = snip_el.get_text(" ", strip=True) if snip_el else ""
            if title and snip:
                rows.append(f"• {title}: {snip[:180]}")
            elif title:
                rows.append(f"• {title}")
        if rows:
            return "[Kết quả tìm kiếm Web]:\n" + "\n".join(rows)
        return None
    except Exception:
        return None


async def _fetch_news_rss(client: httpx.AsyncClient, q: str) -> str | None:
    # Try Google News RSS first, automatically fall back to Bing News RSS
    try:
        rg = await client.get(
            "https://news.google.com/rss/search",
            params={"q": q, "hl": "vi", "gl": "VN", "ceid": "VN:vi"},
            headers=BROWSER_HEADERS,
            timeout=5.0,
        )
        if rg.status_code == 200 and "<item>" in rg.text:
            root = ET.fromstring(rg.text)
            titles = [it.findtext("title").strip() for it in root.findall(".//item")[:4] if it.findtext("title")]
            if titles:
                return "[Tin tức Google News]:\n" + "\n".join(f"• {t}" for t in titles)
    except Exception:
        pass

    try:
        rb = await client.get(
            "https://www.bing.com/news/search",
            params={"q": q, "format": "rss"},
            headers=BROWSER_HEADERS,
            timeout=5.0,
        )
        if rb.status_code == 200 and "<item>" in rb.text:
            root = ET.fromstring(rb.text)
            titles = [it.findtext("title").strip() for it in root.findall(".//item")[:4] if it.findtext("title")]
            if titles:
                return "[Tin tức Bing News]:\n" + "\n".join(f"• {t}" for t in titles)
    except Exception:
        pass
    return None


async def tool_google_wiki_search(query: Any) -> str:
    q = (str(query) if query is not None else "").strip()
    if not q:
        return "Vui lòng nhập từ khóa hoặc câu hỏi cần tìm kiếm."

    cache_key = f"gwsearch:{_norm_vi(q)}"
    cached = _get_cached(cache_key, ttl_sec=600)
    if cached:
        return cached

    async with httpx.AsyncClient(timeout=8.0, follow_redirects=True) as client:
        wiki_vi, wiki_en, ddg_ia, ddg_html, news_rss = await asyncio.gather(
            _fetch_wiki_summary(client, "vi", q),
            _fetch_wiki_summary(client, "en", q),
            _fetch_ddg_ia(client, q),
            _fetch_ddg_html(client, q),
            _fetch_news_rss(client, q),
            return_exceptions=True,
        )

    sections: list[str] = []
    if isinstance(wiki_vi, str) and wiki_vi:
        sections.append(wiki_vi)
    is_ascii_tech = bool(re.fullmatch(r"[A-Za-z0-9\s\-_+.]{2,60}", q))
    if isinstance(wiki_en, str) and wiki_en:
        if not (isinstance(wiki_vi, str) and wiki_vi) or is_ascii_tech:
            sections.append(wiki_en)
    if isinstance(ddg_ia, str) and ddg_ia:
        sections.append(ddg_ia)
    if isinstance(ddg_html, str) and ddg_html:
        sections.append(ddg_html)
    if isinstance(news_rss, str) and news_rss:
        sections.append(news_rss)

    if not sections:
        return f"Hiện chưa tìm thấy thông tin phù hợp cho '{q}' từ Wikipedia, DuckDuckGo hay tin tức."

    res = f"Kết quả tìm kiếm tổng hợp cho '{q}':\n\n" + "\n\n".join(sections)
    return _set_cached(cache_key, res)


# ---------------------------------------------------------------------------
# 24. ENGLISH SPEAKING PRACTICE (FAMILY TUTOR)
# ---------------------------------------------------------------------------
_ENGLISH_SCENARIOS: dict[str, dict[str, Any]] = {
    "greeting": {
        "title": "Chào hỏi & Làm quen (Greetings & Introductions)",
        "levels": {
            "beginner": {
                "situation": "Bạn vừa gặp một người bạn mới và muốn giới thiệu tên, quê quán.",
                "dialogue": [
                    "A: Hi! Nice to meet you. What is your name? (Chào bạn! Rất vui được gặp bạn. Bạn tên gì?)",
                    "B: Hello! My name is Minh. I am from Vietnam. (Chào bạn! Mình tên là Minh. Mình đến từ Việt Nam.)",
                ],
                "vocab": [
                    "Nice to meet you (/naɪs tuː miːt juː/) - Rất vui được gặp bạn | Mẹo: Bật rõ âm cuối /t/ ở 'meet'.",
                    "From (/frɒm/) - Đến từ | Mẹo: Đọc rõ phụ âm đầu /fr/ thay vì đọc thành 'phờ-rom'.",
                    "Name (/neɪm/) - Tên | Mẹo: Khép môi phát âm /m/ ở cuối từ, không bỏ âm đuôi.",
                ],
                "follow_ups": ["What is your name and where are you from?", "How are you doing today?"],
            },
            "intermediate": {
                "situation": "Trò chuyện tự nhiên về công việc và sở thích khi mới quen đồng nghiệp.",
                "dialogue": [
                    "A: How long have you been working in this field? (Bạn làm trong lĩnh vực này bao lâu rồi?)",
                    "B: I have been an engineer for three years. In my free time, I love traveling. (Mình làm kỹ sư được 3 năm rồi. Lúc rảnh mình thích đi du lịch.)",
                ],
                "vocab": [
                    "Field (/fiːld/) - Lĩnh vực | Mẹo: Kéo dài nguyên âm /iː/ và bật nhẹ cụm cuối /ld/.",
                    "Engineer (/ˌendʒɪˈnɪər/) - Kỹ sư | Mẹo: Nhấn trọng âm vào âm tiết cuối '-neer'.",
                    "Free time (/friː taɪm/) - Thời gian rảnh | Mẹo: Bật âm /t/ rõ ở 'time'.",
                ],
                "follow_ups": ["What do you usually do on weekends?", "Could you tell me a little bit about your job?"],
            },
            "advanced": {
                "situation": "Giao lưu kết nối (networking) tại hội thảo quốc tế.",
                "dialogue": [
                    "A: It is a pleasure connecting with you. What brings you to this conference? (Rất hân hạnh kết nối với bạn. Điều gì đưa bạn tới hội thảo này?)",
                    "B: I am exploring potential partnerships in smart robotics and AI. (Mình đang tìm kiếm cơ hội hợp tác về robot thông minh và AI.)",
                ],
                "vocab": [
                    "Pleasure (/ˈpleʒər/) - Niềm hân hạnh | Mẹo: Âm giữa là /ʒ/ như chữ 'giờ' nhẹ, rung dây thanh.",
                    "Partnership (/ˈpɑːrtnərʃɪp/) - Quan hệ hợp tác | Mẹo: Tròn môi âm /ʃ/ ở '-ship'.",
                    "Conference (/ˈkɒnfərəns/) - Hội thảo | Mẹo: Nhấn âm tiết đầu 'CON-'.",
                ],
                "follow_ups": ["What projects are you currently focusing on?", "How do you see AI shaping your industry?"],
            },
        },
    },
    "restaurant": {
        "title": "Gọi món tại Nhà hàng (Ordering Food at a Restaurant)",
        "levels": {
            "beginner": {
                "situation": "Bạn vào quán ăn và muốn gọi món cùng đồ uống.",
                "dialogue": [
                    "Waiter: Good evening! Are you ready to order? (Chào buổi tối! Bạn sẵn sàng gọi món chưa?)",
                    "You: Yes, I would like beef noodle soup and a glass of water, please. (Vâng, cho mình một bát phở bò và một ly nước lọc nhé.)",
                ],
                "vocab": [
                    "I would like... (/aɪ wʊd laɪk/) - Tôi muốn gọi... | Mẹo: Lịch sự hơn 'I want'; bật âm /k/ ở 'like'.",
                    "Menu (/ˈmenjuː/) - Thực đơn | Mẹo: Nhấn âm đầu 'ME-nyu', không đọc là 'mê-nu'.",
                    "Bill / Check (/bɪl/) - Hóa đơn | Mẹo: 'Could I have the bill, please?'",
                ],
                "follow_ups": ["What would you like to drink?", "Would you like anything else for dessert?"],
            },
            "intermediate": {
                "situation": "Hỏi thành phần món ăn và dặn đầu bếp làm ít cay.",
                "dialogue": [
                    "You: Excuse me, does this dish contain peanuts? I am allergic to them. (Xin lỗi, món này có lạc không? Mình bị dị ứng lạc.)",
                    "Waiter: No, it does not. Would you like it mild or spicy? (Không ạ. Bạn muốn ăn ít cay hay cay nhiều?)",
                ],
                "vocab": [
                    "Allergic (/əˈlɜːrdʒɪk/) - Dị ứng | Mẹo: Nhấn âm hai '-LER-'.",
                    "Contain (/kənˈteɪn/) - Chứa thành phần | Mẹo: Bật âm /n/ cuối.",
                    "Recommend (/ˌrekəˈmend/) - Gợi ý món ngon | Mẹo: Nhấn âm ba '-MEND'.",
                ],
                "follow_ups": ["What is the chef's special today?", "Could you make it less spicy, please?"],
            },
            "advanced": {
                "situation": "Đặt bàn trước và góp ý tinh tế về trải nghiệm món ăn.",
                "dialogue": [
                    "You: We have a reservation under the name Kien for seven o'clock. (Chúng tôi có đặt bàn tên Kiên lúc 7 giờ.)",
                    "Waiter: Right this way. Let me know if the steak is cooked to your liking. (Mời đi lối này. Hãy báo tôi nếu bít-tết hợp khẩu vị bạn.)",
                ],
                "vocab": [
                    "Reservation (/ˌrezərˈveɪʃən/) - Đặt bàn trước | Mẹo: Nhấn âm '-VA-'.",
                    "Appetizer (/ˈæpɪtaɪzər/) - Món khai vị | Mẹo: Nhấn âm đầu 'AP-'.",
                    "To my liking (/tuː maɪ ˈlaɪkɪŋ/) - Hợp khẩu vị của tôi.",
                ],
                "follow_ups": ["Do you prefer medium-rare or well-done?", "How did you find the main course?"],
            },
        },
    },
    "travel": {
        "title": "Du lịch & Sân bay (Travel & Airport)",
        "levels": {
            "beginner": {
                "situation": "Làm thủ tục check-in tại sân bay và hỏi đường tới cổng lên máy bay.",
                "dialogue": [
                    "Staff: May I see your passport and boarding pass, please? (Cho tôi xem hộ chiếu và thẻ lên máy bay?)",
                    "You: Here you are. Excuse me, where is Gate 12? (Đây ạ. Xin lỗi, Cổng số 12 ở đâu vậy?)",
                ],
                "vocab": [
                    "Passport (/ˈpɑːspɔːrt/) - Hộ chiếu | Mẹo: Bật rõ âm /s/ ở giữa và /t/ ở cuối.",
                    "Boarding pass (/ˈbɔːrdɪŋ pɑːs/) - Thẻ lên tàu bay | Mẹo: Xì nhẹ âm /s/ cuối 'pass'.",
                    "Luggage (/ˈlʌɡɪdʒ/) - Hành lý | Mẹo: Kết thúc bằng âm /dʒ/ ('giờ'), không đọc là 'lắc-gây'.",
                ],
                "follow_ups": ["Window seat or aisle seat, please?", "Where are you traveling to today?"],
            },
            "intermediate": {
                "situation": "Hỏi thông tin xe buýt/tàu điện từ sân bay về trung tâm thành phố.",
                "dialogue": [
                    "You: How long does it take to get to the city center by train? (Đi tàu vào trung tâm thành phố mất bao lâu?)",
                    "Local: About thirty minutes. You should buy a return ticket to save money. (Khoảng 30 phút. Bạn nên mua vé khứ hồi cho tiết kiệm.)",
                ],
                "vocab": [
                    "Itinerary (/aɪˈtɪnərəri/) - Lịch trình du lịch | Mẹo: Nhấn âm hai '-TI-'.",
                    "Aisle (/aɪl/) - Lối đi trên máy bay (câm chữ 's') | Mẹo: Đọc là 'ai-ồ'.",
                    "Departure (/dɪˈpɑːrtʃər/) - Khởi hành | Mẹo: Nhấn âm '-PAR-'.",
                ],
                "follow_ups": ["Have you booked your hotel near the station?", "What places do you plan to visit?"],
            },
            "advanced": {
                "situation": "Xử lý tình huống chuyến bay bị hoãn (delay) tại quầy hãng hàng không.",
                "dialogue": [
                    "You: My connecting flight has been delayed by two hours. Could you rebook me on the next available flight? (Chuyến bay nối chuyến bị trễ 2 tiếng. Bạn đặt lại giúp tôi chuyến sớm nhất kế tiếp được không?)",
                    "Agent: Certainly, let me check alternative routes for you right away. (Chắc chắn rồi, để tôi kiểm tra tuyến thay thế ngay.)",
                ],
                "vocab": [
                    "Connecting flight (/kəˈnektɪŋ flaɪt/) - Chuyến bay nối chuyến.",
                    "Alternative (/ɔːlˈtɜːrnətɪv/) - Phương án thay thế | Mẹo: Nhấn âm '-TER-'.",
                    "Compensation (/ˌkɒmpənˈseɪʃən/) - Bồi thường hỗ trợ.",
                ],
                "follow_ups": ["Would you like a meal voucher while waiting?", "Do you have checked baggage on that flight?"],
            },
        },
    },
    "shopping": {
        "title": "Mua sắm & Mặc cả (Shopping & Prices)",
        "levels": {
            "beginner": {
                "situation": "Hỏi giá áo và chọn kích cỡ phù hợp.",
                "dialogue": [
                    "You: Excuse me, how much is this T-shirt? (Xin lỗi, chiếc áo thun này giá bao nhiêu?)",
                    "Clerk: It is twenty dollars. What size do you wear? (Giá 20 đô. Bạn mặc cỡ nào?)",
                ],
                "vocab": [
                    "How much is it? (/haʊ mʌtʃ ɪz ɪt/) - Cái này bao nhiêu tiền? | Mẹo: Không nói 'how many price'.",
                    "Try it on (/traɪ ɪt ɒn/) - Mặc thử | Mẹo: Nối âm 'try-yit-on'.",
                    "Receipt (/rɪˈsiːt/) - Hóa đơn (chữ 'p' bị câm) | Mẹo: Đọc là 'ri-xít'.",
                ],
                "follow_ups": ["Do you have this in a medium size?", "Can I pay by credit card?"],
            },
            "intermediate": {
                "situation": "Hỏi chương trình giảm giá hoặc đổi trả hàng.",
                "dialogue": [
                    "You: Is this jacket on sale, and what is your return policy? (Áo khoác này có đang giảm giá không, và chính sách đổi trả thế nào?)",
                    "Clerk: Yes, it is twenty percent off. You can exchange it within seven days with the receipt. (Đang giảm 20%. Bạn được đổi trong 7 ngày nếu còn hóa đơn.)",
                ],
                "vocab": [
                    "Discount (/ˈdɪskaʊnt/) - Giảm giá | Mẹo: Bật rõ âm /nt/ cuối.",
                    "Refund (/ˈriːfʌnd/) - Hoàn tiền.",
                    "Reasonable (/ˈriːzənəbl/) - Giá cả hợp lý.",
                ],
                "follow_ups": ["Are you looking for anything specific today?", "Would you like it gift-wrapped?"],
            },
            "advanced": {
                "situation": "So sánh chất lượng và thương lượng mức giá ưu đãi khi mua số lượng lớn.",
                "dialogue": [
                    "You: If we purchase ten units, could you offer a bulk discount? (Nếu mua 10 chiếc, bên bạn có giảm giá theo số lượng không?)",
                    "Clerk: For orders of ten or more, we can knock fifteen percent off the retail price. (Từ 10 chiếc trở lên bên mình giảm 15% giá bán lẻ.)",
                ],
                "vocab": [
                    "Purchase (/ˈpɜːrtʃəs/) - Mua sắm (trang trọng).",
                    "Bulk discount (/bʌlk ˈdɪskaʊnt/) - Chiết khấu mua sỉ.",
                    "Warranty (/ˈwɒrənti/) - Bảo hành.",
                ],
                "follow_ups": ["What kind of warranty comes with this product?", "How soon can you deliver the order?"],
            },
        },
    },
    "job_interview": {
        "title": "Phỏng vấn Xin việc (Job Interview)",
        "levels": {
            "beginner": {
                "situation": "Giới thiệu bản thân và điểm mạnh trong buổi phỏng vấn.",
                "dialogue": [
                    "Interviewer: Tell me about yourself. (Hãy giới thiệu về bản thân bạn.)",
                    "You: I am a hard-working graduate. My strength is teamwork and fast learning. (Tôi là sinh viên mới tốt nghiệp chăm chỉ. Điểm mạnh của tôi là làm việc nhóm và học hỏi nhanh.)",
                ],
                "vocab": [
                    "Strength (/streŋθ/) - Điểm mạnh | Mẹo: Đưa đầu lưỡi nhẹ giữa hai hàm răng cho âm /θ/ cuối.",
                    "Experience (/ɪkˈspɪəriəns/) - Kinh nghiệm | Mẹo: Đọc rõ âm /s/ cuối.",
                    "Teamwork (/ˈtiːmwɜːrk/) - Làm việc nhóm.",
                ],
                "follow_ups": ["Why do you want to work for our company?", "What are your hobbies outside work?"],
            },
            "intermediate": {
                "situation": "Trả lời câu hỏi về kinh nghiệm giải quyết vấn đề.",
                "dialogue": [
                    "Interviewer: How do you handle tight deadlines? (Bạn xử lý áp lực hạn chót gấp gáp như thế nào?)",
                    "You: I prioritize urgent tasks first and communicate clearly with my team. (Tôi ưu tiên việc khẩn cấp trước và trao đổi rõ ràng với nhóm.)",
                ],
                "vocab": [
                    "Prioritize (/praɪˈɒrɪtaɪz/) - Sắp xếp thứ tự ưu tiên.",
                    "Deadline (/ˈdedlaɪn/) - Hạn chót | Mẹo: Bật âm /d/ nhẹ ở 'dead'.",
                    "Achievement (/əˈtʃiːvmənt/) - Thành tích.",
                ],
                "follow_ups": ["Can you share a challenge you overcame recently?", "Where do you see yourself in three years?"],
            },
            "advanced": {
                "situation": "Thảo luận mức lương kỳ vọng và định hướng đóng góp.",
                "dialogue": [
                    "Interviewer: What are your salary expectations for this role? (Mức lương kỳ vọng của bạn cho vị trí này là bao nhiêu?)",
                    "You: Based on my experience and market rates, I am aiming for a competitive package, though I am open to discussing overall benefits. (Dựa trên kinh nghiệm và mặt bằng chung, tôi kỳ vọng mức đãi ngộ cạnh tranh nhưng sẵn sàng trao đổi thêm.)",
                ],
                "vocab": [
                    "Expectation (/ˌekspekˈteɪʃən/) - Kỳ vọng.",
                    "Competitive (/kəmˈpetətɪv/) - Cạnh tranh | Mẹo: Nhấn âm hai '-PE-'.",
                    "Contribute (/kənˈtrɪbjuːt/) - Đóng góp.",
                ],
                "follow_ups": ["Do you have any questions for our hiring team?", "When would you be available to start?"],
            },
        },
    },
    "hotel": {
        "title": "Khách sạn & Lưu trú (Hotel Check-in)",
        "levels": {
            "beginner": {
                "situation": "Nhận phòng khách sạn và hỏi mật khẩu Wi-Fi.",
                "dialogue": [
                    "You: Hello, I would like to check in. Here is my booking confirmation. (Chào bạn, tôi muốn nhận phòng. Đây là xác nhận đặt phòng.)",
                    "Receptionist: Welcome! Your room is on the third floor. Here is the Wi-Fi password. (Chào mừng! Phòng bạn ở tầng 3. Đây là mật khẩu Wi-Fi.)",
                ],
                "vocab": [
                    "Check in / Check out - Nhận phòng / Trả phòng.",
                    "Third floor (/θɜːrd flɔːr/) - Tầng ba | Mẹo: Âm 'th' thè nhẹ đầu lưỡi.",
                    "Breakfast (/ˈbrekfəst/) - Bữa sáng | Mẹo: Đọc là 'bréc-fớt', không đọc là 'brếch-phát'.",
                ],
                "follow_ups": ["What time is breakfast served?", "Could I have an extra key card?"],
            },
            "intermediate": {
                "situation": "Nhờ lễ tân xử lý điều hòa hoặc xin trả phòng muộn.",
                "dialogue": [
                    "You: Excuse me, the air conditioner in my room is not cooling properly. Could someone check it? (Xin lỗi, điều hòa phòng tôi không mát lắm. Có thể cho người kiểm tra giúp không?)",
                    "Receptionist: I apologize for the inconvenience. We will send maintenance right away. (Rất xin lỗi vì sự bất tiện. Chúng tôi sẽ cử kỹ thuật viên lên ngay.)",
                ],
                "vocab": [
                    "Air conditioner (/eər kənˈdɪʃənər/) - Máy điều hòa.",
                    "Inconvenience (/ˌɪnkənˈviːniəns/) - Sự bất tiện.",
                    "Late check-out - Trả phòng muộn.",
                ],
                "follow_ups": ["Would you like us to move you to another room?", "Do you need a taxi to the airport tomorrow?"],
            },
            "advanced": {
                "situation": "Yêu cầu nâng hạng phòng và dịch vụ doanh nhân.",
                "dialogue": [
                    "You: Is there any chance of upgrading to a quiet room with a city view? (Không biết có thể nâng cấp lên phòng yên tĩnh nhìn ra thành phố không?)",
                    "Receptionist: Let me check our availability for tonight and give you a complimentary upgrade. (Để tôi kiểm tra phòng trống tối nay và hỗ trợ nâng hạng miễn phí giúp bạn.)",
                ],
                "vocab": [
                    "Complimentary (/ˌkɒmplɪˈmentəri/) - Miễn phí tặng kèm.",
                    "Availability (/əˌveɪləˈbɪləti/) - Tình trạng phòng trống.",
                    "Concierge (/ˌkɒnsiˈeərʒ/) - Quầy hỗ trợ khách du lịch.",
                ],
                "follow_ups": ["Would you like wake-up call service at 6 AM?", "How has your stay been so far?"],
            },
        },
    },
    "doctor": {
        "title": "Khám bệnh & Hiệu thuốc (At the Doctor / Pharmacy)",
        "levels": {
            "beginner": {
                "situation": "Mô tả triệu chứng cảm sốt đơn giản cho bác sĩ.",
                "dialogue": [
                    "Doctor: What seems to be the problem today? (Hôm nay bạn cảm thấy không khỏe ở đâu?)",
                    "You: I have a headache and a sore throat since yesterday. (Tôi bị đau đầu và đau họng từ hôm qua.)",
                ],
                "vocab": [
                    "Headache (/ˈhedeɪk/) - Đau đầu | Mẹo: Đuôi '-ache' đọc là /eɪk/, không đọc là 'ách'.",
                    "Sore throat (/sɔːr θrəʊt/) - Đau họng.",
                    "Fever (/ˈfiːvər/) - Sốt.",
                ],
                "follow_ups": ["Do you have a cough or a runny nose?", "Are you taking any medicine right now?"],
            },
            "intermediate": {
                "situation": "Hỏi liều lượng uống thuốc tại nhà thuốc.",
                "dialogue": [
                    "You: How often should I take these tablets, before or after meals? (Tôi nên uống thuốc này mấy lần một ngày, trước hay sau bữa ăn?)",
                    "Pharmacist: Take two tablets twice a day after meals and drink plenty of water. (Uống 2 viên mỗi lần, ngày 2 lần sau ăn và uống nhiều nước.)",
                ],
                "vocab": [
                    "Prescription (/prɪˈskrɪpʃən/) - Đơn thuốc.",
                    "Symptom (/ˈsɪmptəm/) - Triệu chứng.",
                    "Dosage (/ˈdəʊsɪdʒ/) - Liều lượng.",
                ],
                "follow_ups": ["Does this medicine cause drowsiness?", "How many days will it take to recover?"],
            },
            "advanced": {
                "situation": "Trao đổi tiền sử dị ứng và lời khuyên phục hồi sức khỏe.",
                "dialogue": [
                    "You: I have a mild sensitivity to penicillin, so I would prefer an alternative antibiotic if needed. (Tôi hơi nhạy cảm với penicillin nên muốn đổi sang kháng sinh khác nếu cần.)",
                    "Doctor: Thank you for letting me know. Let us run a quick blood test to be sure. (Cảm ơn bạn đã báo. Chúng ta xét nghiệm máu nhanh để chắc chắn nhé.)",
                ],
                "vocab": [
                    "Antibiotic (/ˌæntibaɪˈɒtɪk/) - Kháng sinh.",
                    "Sensitivity (/ˌsensəˈtɪvəti/) - Độ nhạy cảm / dị ứng nhẹ.",
                    "Diagnosis (/ˌdaɪəɡˈnəʊsɪs/) - Chẩn đoán.",
                ],
                "follow_ups": ["Have you experienced any dizziness lately?", "Would you recommend any dietary changes?"],
            },
        },
    },
    "family": {
        "title": "Gia đình & Trò chuyện với bé (Family & Kids)",
        "levels": {
            "beginner": {
                "situation": "Hỏi thăm các thành viên trong gia đình và thói quen ở nhà.",
                "dialogue": [
                    "A: How many people are there in your family? (Gia đình bạn có mấy người?)",
                    "B: There are four people: my parents, my sister, and me. (Có 4 người: bố mẹ, chị gái và mình.)",
                ],
                "vocab": [
                    "Parents (/ˈpeərənts/) - Bố mẹ | Mẹo: Đọc đủ âm /ts/ ở cuối khi nói số nhiều.",
                    "Sibling (/ˈsɪblɪŋ/) - Anh chị em ruột.",
                    "Dinner (/ˈdɪnər/) - Bữa tối.",
                ],
                "follow_ups": ["What do you like doing with your family?", "Who cooks dinner in your home?"],
            },
            "intermediate": {
                "situation": "Kể về kỷ niệm gia đình vào dịp cuối tuần hoặc ngày Tết.",
                "dialogue": [
                    "A: What is your favorite family tradition? (Truyền thống gia đình bạn thích nhất là gì?)",
                    "B: We always gather on Sunday evenings to cook hotpot and talk together. (Nhà mình luôn quây quần tối Chủ nhật ăn lẩu và trò chuyện.)",
                ],
                "vocab": [
                    "Gather (/ˈɡæðər/) - Quây quần tụ họp | Mẹo: Âm 'th' rung /ð/.",
                    "Tradition (/trəˈdɪʃən/) - Truyền thống.",
                    "Quality time (/ˈkwɒləti taɪm/) - Thời gian gắn kết bên nhau.",
                ],
                "follow_ups": ["Do your grandparents live nearby?", "What was your best childhood memory?"],
            },
            "advanced": {
                "situation": "Thảo luận cách cân bằng giữa công việc và cuộc sống gia đình.",
                "dialogue": [
                    "A: How do you maintain work-life balance with a busy schedule? (Bạn giữ cân bằng công việc và gia đình thế nào khi lịch trình bận rộn?)",
                    "B: I set clear boundaries after seven PM so I can be fully present with my children. (Mình đặt ranh giới rõ sau 7 giờ tối để toàn tâm bên các con.)",
                ],
                "vocab": [
                    "Boundary (/ˈbaʊndəri/) - Ranh giới / giới hạn.",
                    "Upbringing (/ˈʌpbrɪŋɪŋ/) - Sự nuôi dạy trưởng thành.",
                    "Supportive (/səˈpɔːrtɪv/) - Luôn ủng hộ động viên.",
                ],
                "follow_ups": ["What values do you hope to pass on to the next generation?", "How do you resolve disagreements at home?"],
            },
        },
    },
    "daily": {
        "title": "Giao tiếp Hàng ngày (Daily Small Talk)",
        "levels": {
            "beginner": {
                "situation": "Trò chuyện về thời tiết, cà phê sáng và kế hoạch trong ngày.",
                "dialogue": [
                    "A: The weather is so nice today! Do you want to grab a coffee? (Hôm nay thời tiết đẹp quá! Đi làm ly cà phê không?)",
                    "B: Sure! I usually drink iced milk coffee every morning. (Chắc chắn rồi! Sáng nào mình cũng uống cà phê sữa đá.)",
                ],
                "vocab": [
                    "Weather (/ˈweðər/) - Thời tiết | Mẹo: Âm /ð/ rung nhẹ lưỡi.",
                    "Grab a coffee (/ɡræb ə ˈkɒfi/) - Đi uống cà phê nhanh.",
                    "Usually (/ˈjuːʒuəli/) - Thường xuyên.",
                ],
                "follow_ups": ["What is your plan for today?", "Do you prefer tea or coffee?"],
            },
            "intermediate": {
                "situation": "Chia sẻ về thói quen tập thể dục và giải trí.",
                "dialogue": [
                    "A: Have you been working out lately? You look very energetic! (Dạo này bạn có tập thể dục không? Trông bạn rất tràn đầy năng lượng!)",
                    "B: Thanks! I try to jog for thirty minutes after work to clear my mind. (Cảm ơn! Mình cố chạy bộ 30 phút sau giờ làm cho thư thái đầu óc.)",
                ],
                "vocab": [
                    "Energetic (/ˌenərˈdʒetɪk/) - Tràn đầy năng lượng.",
                    "Work out (/wɜːrk aʊt/) - Tập luyện thể thao.",
                    "Clear my mind - Thư giãn đầu óc.",
                ],
                "follow_ups": ["What kind of music or movies do you enjoy?", "How do you unwind after a long day?"],
            },
            "advanced": {
                "situation": "Trao đổi quan điểm về thói quen sử dụng công nghệ và AI.",
                "dialogue": [
                    "A: Do you think voice assistants make daily life more productive? (Bạn có nghĩ trợ lý giọng nói giúp cuộc sống hiệu quả hơn không?)",
                    "B: Definitely, especially when they automate routine tasks and help us practice languages naturally. (Chắc chắn rồi, nhất là khi tự động hóa việc lặt vặt và giúp luyện ngoại ngữ tự nhiên.)",
                ],
                "vocab": [
                    "Productive (/prəˈdʌktɪv/) - Năng suất, hiệu quả.",
                    "Automate (/ˈɔːtəmeɪt/) - Tự động hóa.",
                    "Routine (/ruːˈtiːn/) - Thói quen thường nhật.",
                ],
                "follow_ups": ["What habit has improved your life the most this year?", "How do you stay motivated when learning new skills?"],
            },
        },
    },
}

_ENGLISH_TOPIC_ALIASES: dict[str, str] = {
    "greeting": "greeting", "chao hoi": "greeting", "lam quen": "greeting", "gioi thieu": "greeting",
    "restaurant": "restaurant", "nha hang": "restaurant", "goi mon": "restaurant", "an uong": "restaurant", "quan an": "restaurant",
    "travel": "travel", "du lich": "travel", "san bay": "travel", "may bay": "travel",
    "shopping": "shopping", "mua sam": "shopping", "di cho": "shopping", "mac ca": "shopping", "hoi gia": "shopping",
    "job interview": "job_interview", "job_interview": "job_interview", "interview": "job_interview", "phong van": "job_interview", "xin viec": "job_interview",
    "hotel": "hotel", "khach san": "hotel", "dat phong": "hotel",
    "doctor": "doctor", "kham benh": "doctor", "benh vien": "doctor", "bac si": "doctor", "hieu thuoc": "doctor",
    "family": "family", "gia dinh": "family", "tre em": "family", "be": "family",
    "daily": "daily", "hang ngay": "daily", "tu do": "daily", "giao tiep": "daily", "small talk": "daily",
}


def _review_vietnamese_english(sentence: Any) -> str:
    raw_s = str(sentence) if sentence is not None else ""
    s = re.sub(r"\s+", " ", raw_s.strip())
    if not s:
        return ""

    tips: list[str] = []
    improved = s

    # 1. Missing "to be" before very/really + adjective ("I very happy", "She very tired")
    if re.search(r"\b(I|you|we|they|he|she|it)\s+(very|really|so)\s+(happy|sad|tired|hungry|busy|good|bad|excited|hot|cold)\b", improved, re.I):
        tips.append("• Thiếu động từ 'to be': Tiếng Việt hay nói 'Tôi rất vui' nên dễ quên am/is/are -> Ví dụ: 'I am very happy' hoặc 'She is really busy'.")
        improved = re.sub(r"\b(I)\s+(very|really|so)\b", r"\1 am \2", improved, flags=re.I)
        improved = re.sub(r"\b(you|we|they)\s+(very|really|so)\b", r"\1 are \2", improved, flags=re.I)
        improved = re.sub(r"\b(he|she|it)\s+(very|really|so)\b", r"\1 is \2", improved, flags=re.I)

    # 2. "I am agree" -> "I agree"
    if re.search(r"\b(I\s+am|you\s+are|we\s+are|they\s+are|he\s+is|she\s+is)\s+agree\b", improved, re.I):
        tips.append("• Thừa 'to be' trước động từ 'agree': 'agree' đã là động từ thường -> chỉ nói 'I agree', KHÔNG nói 'I am agree'.")
        improved = re.sub(r"\b(I)\s+am\s+agree\b", r"\1 agree", improved, flags=re.I)
        improved = re.sub(r"\b(you|we|they)\s+are\s+agree\b", r"\1 agree", improved, flags=re.I)
        improved = re.sub(r"\b(he|she)\s+is\s+agree\b", r"\1 agrees", improved, flags=re.I)

    # 3. "very like" / "very love" -> "really like" / "love ... very much"
    if re.search(r"\bvery\s+(like|love|enjoy|want|miss)\b", improved, re.I):
        tips.append("• Không dùng 'very' đứng trước động từ như 'very like': Hãy đổi thành 'really like' hoặc đặt 'very much' ở cuối câu ('I like it very much').")
        improved = re.sub(r"\bvery\s+(like|love|enjoy|want|miss)\b", r"really \1", improved, flags=re.I)

    # 4. "go to home" / "go to shopping"
    if re.search(r"\bgo\s+to\s+home\b", improved, re.I):
        tips.append("• Cụm 'go home' KHÔNG có 'to' ở giữa (không nói 'go to home').")
        improved = re.sub(r"\bgo\s+to\s+home\b", "go home", improved, flags=re.I)
    if re.search(r"\bgo\s+to\s+(shopping|swimming|fishing|camping)\b", improved, re.I):
        tips.append("• Với hoạt động V-ing dùng 'go + V-ing' (go shopping, go swimming), bỏ 'to'.")
        improved = re.sub(r"\bgo\s+to\s+(shopping|swimming|fishing|camping)\b", r"go \1", improved, flags=re.I)

    # 5. "how many price" / "how much cost"
    if re.search(r"\bhow\s+(many|much)\s+price\b", improved, re.I):
        tips.append("• Hỏi giá tiền trong tiếng Anh nói 'How much is it?' hoặc 'How much does it cost?', không dùng 'how many price'.")
        improved = "How much is it?"

    # 6. Subject-verb errors ("I has", "he/she don't", "he have")
    if re.search(r"\bI\s+has\b", improved, re.I):
        tips.append("• Chủ ngữ 'I' đi với 'have', không dùng 'I has'.")
        improved = re.sub(r"\bI\s+has\b", "I have", improved, flags=re.I)
    if re.search(r"\b(he|she|it)\s+don'?t\b", improved, re.I):
        tips.append("• Chủ ngữ số ít 'he/she/it' dùng 'doesn't', không dùng 'don't'.")
        improved = re.sub(r"\b(he|she|it)\s+don'?t\b", r"\1 doesn't", improved, flags=re.I)
    if re.search(r"\b(he|she|it)\s+have\b", improved, re.I):
        tips.append("• Chủ ngữ số ít 'he/she/it' chia động từ là 'has'.")
        improved = re.sub(r"\b(he|she|it)\s+have\b", r"\1 has", improved, flags=re.I)

    # 7. "a + vowel" ("a apple", "a hour")
    if re.search(r"\ba\s+(apple|orange|egg|umbrella|hour|engineer|english)\b", improved, re.I):
        tips.append("• Trước âm nguyên âm (u, e, o, a, i) hoặc âm câm như 'hour', dùng 'an' thay cho 'a'.")
        improved = re.sub(r"\ba\s+(apple|orange|egg|umbrella|hour|engineer|english)\b", r"an \1", improved, flags=re.I)

    # 8. Missing plural -s after number >= 2
    if re.search(r"\b(two|three|four|five|six|seven|eight|nine|ten|[2-9]|\d{2,})\s+(book|apple|cup|ticket|day|year|hour|friend|dollar)\b", improved, re.I):
        tips.append("• Danh từ đếm được đi sau số từ 2 trở lên nhớ thêm đuôi số nhiều '-s/-es' và đọc rõ âm gió /s/ hoặc /z/ ở cuối.")
        improved = re.sub(
            r"\b(two|three|four|five|six|seven|eight|nine|ten|[2-9]|\d{2,})\s+(book|apple|cup|ticket|day|year|hour|friend|dollar)\b",
            r"\1 \2s",
            improved,
            flags=re.I,
        )

    # Pronunciation reminders tailored for Vietnamese speakers
    pron_notes: list[str] = []
    if re.search(r"th", s, re.I):
        pron_notes.append("âm 'th' (đặt nhẹ đầu lưỡi giữa hai hàm răng)")
    if re.search(r"\w+(t|d|k|p|s|ch|sh|ed)\b", s, re.I):
        pron_notes.append("âm gió/âm bật cuối từ (như -t, -d, -k, -s, -ed) để câu nghe rõ và tự nhiên")

    out_lines = [f"Nhận xét câu tiếng Anh của bạn: \"{s}\""]
    if tips:
        out_lines.append("Điểm cần lưu ý:")
        out_lines.extend(tips)
        out_lines.append(f"• Câu tự nhiên hơn: \"{improved}\"")
    else:
        out_lines.append("• Cấu trúc câu khá tốt và tự nhiên! Bạn có thể tự tin nói câu này trong giao tiếp.")
    if pron_notes:
        out_lines.append("• Mẹo phát âm khi đọc to: Chú ý bật rõ " + " và ".join(pron_notes) + ".")
    return "\n".join(out_lines)


async def _lookup_english_word(word: str) -> str | None:
    w_clean = word.strip().lower()
    cache_key = f"dict:{w_clean}"
    cached = _get_cached(cache_key, ttl_sec=3600)
    if cached:
        return cached
    try:
        async with httpx.AsyncClient(timeout=4.0, headers=BROWSER_HEADERS) as client:
            r = await client.get(f"https://api.dictionaryapi.dev/api/v2/entries/en/{urllib.parse.quote(w_clean)}")
            if r.status_code != 200:
                return None
            data = r.json()
            if not isinstance(data, list) or not data:
                return None
            entry = data[0]
            phonetic = entry.get("phonetic") or ""
            if not phonetic:
                for p in entry.get("phonetics") or []:
                    if p.get("text"):
                        phonetic = p["text"]
                        break
            meanings_out: list[str] = []
            for m in (entry.get("meanings") or [])[:2]:
                pos = m.get("partOfSpeech") or "word"
                defs = m.get("definitions") or []
                if defs:
                    d0 = defs[0]
                    defn = d0.get("definition") or ""
                    ex = d0.get("example") or ""
                    line = f"• ({pos}): {defn}"
                    if ex:
                        line += f" | Ví dụ: \"{ex}\""
                    meanings_out.append(line)
            if not meanings_out:
                return None
            ipa_txt = f" {phonetic}" if phonetic else ""
            res = (
                f"Tra từ & Phát âm tiếng Anh '{entry.get('word', w_clean)}'{ipa_txt}:\n"
                + "\n".join(meanings_out)
                + "\n• Mẹo luyện nói: Đọc chậm theo phiên âm IPA, giữ đủ âm cuối và đặt câu ngắn với từ vừa tra."
            )
            return _set_cached(cache_key, res)
    except Exception:
        return None


async def tool_english_speaking_practice(topic: Any = "daily", level: Any = "beginner", user_sentence: Any = "") -> str:
    raw_topic = (str(topic) if topic is not None else "daily").strip() or "daily"
    t_norm = _norm_vi(raw_topic)
    raw_level = (str(level) if level is not None else "beginner").strip() or "beginner"
    lv_norm = _norm_vi(raw_level)

    if any(k in lv_norm for k in ("advanced", "nang cao", "kho", "cao")):
        lv_key, lv_label = "advanced", "Nâng cao (Advanced)"
    elif any(k in lv_norm for k in ("intermediate", "trung binh", "kha", "vua")):
        lv_key, lv_label = "intermediate", "Trung bình (Intermediate)"
    else:
        lv_key, lv_label = "beginner", "Cơ bản (Beginner)"

    raw_sentence = (str(user_sentence) if user_sentence is not None else "").strip()
    review_block = _review_vietnamese_english(raw_sentence) if raw_sentence else ""

    # Resolve scenario key
    scen_key = _ENGLISH_TOPIC_ALIASES.get(t_norm)
    if not scen_key:
        for alias, target in _ENGLISH_TOPIC_ALIASES.items():
            if re.search(rf"\b{re.escape(alias)}\b", t_norm):
                scen_key = target
                break

    # Optional 0-cost single-word IPA/meaning lookup when topic is a standalone English word
    dict_block = ""
    if not scen_key:
        m_def = re.match(r"^(?:define|word|tu)\s+([A-Za-z\-]{2,32})$", raw_topic, re.I)
        lookup_word = m_def.group(1) if m_def else (raw_topic if re.fullmatch(r"[A-Za-z\-]{2,32}", raw_topic) else "")
        if lookup_word:
            dict_res = await _lookup_english_word(lookup_word)
            if dict_res:
                dict_block = dict_res

    if not scen_key:
        scen_key = "daily"

    scen = _ENGLISH_SCENARIOS[scen_key]
    lv_data = scen["levels"][lv_key]

    parts: list[str] = []
    if review_block:
        parts.append(review_block)
    if dict_block:
        parts.append(dict_block)

    parts.append(f"Luyện nói Tiếng Anh — {scen['title']} | Trình độ: {lv_label}")
    parts.append(f"Tình huống: {lv_data['situation']}")
    parts.append("Hội thoại mẫu:\n" + "\n".join(f"• {ln}" for ln in lv_data["dialogue"]))
    parts.append("Từ vựng & Mẹo phát âm cho người Việt:\n" + "\n".join(f"• {v}" for v in lv_data["vocab"]))
    parts.append("Câu hỏi tương tác (hãy thử nói to bằng tiếng Anh):\n" + "\n".join(f"• {q}" for q in lv_data["follow_ups"]))

    parts.append(
        "[Gợi ý gia sư AI — Hãy đọc phần sửa câu (nếu có), mời người dùng lặp lại 1 câu mẫu hoặc trả lời 1 câu hỏi tương tác bằng tiếng Anh ở lượt nói tiếp theo.]"
    )
    return "\n\n".join(parts)


# ---------------------------------------------------------------------------
# 25. KIDS STORYTELLING (KỂ CHUYỆN CHO BÉ)
# ---------------------------------------------------------------------------
_KIDS_STORIES: list[dict[str, Any]] = [
    {
        "title": "Tấm Cám",
        "aliases": ("tam cam", "co tam", "ca bong"),
        "tags": ("co tich", "viet nam"),
        "oled_face": "heart",
        "versions": {
            "2-4": (
                "Ngày xửa ngày xưa có cô Tấm rất hiền lành, chăm chỉ và hay giúp đỡ mọi người. "
                "Dù bị dì ghẻ và Cám bắt nạt, Tấm luôn giữ tấm lòng nhân hậu, biết chăm sóc chú cá Bống nhỏ trong giếng. "
                "Nhờ Bụt hiền từ giúp đỡ cùng những chú chim sẻ ngoan ngoãn, Tấm có bộ váy đẹp đi trẩy hội và được gặp nhà vua tốt bụng. "
                "Cuối cùng, cô Tấm hiền lành được sống hạnh phúc mãi mãi trong cung điện ấm áp."
            ),
            "4-8": (
                "Ngày xưa có hai chị em cùng cha khác mẹ là Tấm và Cám. Tấm chăm chỉ, hiền lành nên được Bụt thương. "
                "Mỗi lần Tấm gặp chuyện buồn như mất giỏ tép hay bị trút thóc trộn gạo, Bụt lại hiện lên giúp Tấm nuôi cá Bống và gọi đàn chim sẻ nhặt thóc giúp cô. "
                "Đến ngày hội lớn, nhờ đôi giày thêu xinh đẹp đánh rơi bên dòng suối, nhà vua tìm ra Tấm và đón cô về cung làm hoàng hậu. "
                "Còn mẹ con Cám vì ích kỷ, tham lam nên cuối cùng phải tự rút ra bài học cho sự lười biếng và ghen tị."
            ),
            "8-12": (
                "Truyện cổ tích Tấm Cám kể về hành trình vượt qua gian khổ của cô Tấm mồ côi. Dù liên tục bị mẹ con dì ghẻ bày mưu hãm hại, "
                "Tấm luôn sống ngay thẳng, chăm chỉ và biết sẻ chia: nuôi cá Bống bằng phần cơm của mình, chôn xương cá theo lời Bụt để có quần áo đi hội. "
                "Trải qua nhiều biến cố hóa thân thành chim vàng anh, cây xoan đào, khung cửi và quả thị thơm trong nhà bà lão hàng nước, "
                "sự kiên trì và lương thiện đã giúp Tấm đoàn tụ cùng nhà vua, khẳng định triết lý 'ở hiền gặp lành' của dân tộc Việt Nam."
            ),
        },
        "moral": "Sống hiền lành, chăm chỉ, biết yêu thương mọi người xung quanh thì điều tốt đẹp sẽ đến.",
        "questions": ["Con thích nhân vật nào nhất trong truyện Tấm Cám?", "Nếu gặp bạn buồn, con sẽ làm gì để giúp bạn giống ông Bụt?"],
    },
    {
        "title": "Thánh Gióng (Phù Đổng Thiên Vương)",
        "aliases": ("thanh giong", "phu dong", "giong"),
        "tags": ("lich su", "truyen thuyet", "viet nam"),
        "oled_face": "awe",
        "versions": {
            "2-4": (
                "Ngày xưa ở làng Phù Đổng có cậu bé Gióng lên ba tuổi vẫn chưa biết nói cười. "
                "Thế nhưng khi nghe tin giặc ngoài bờ cõi, Gióng bỗng cất tiếng nói xin đi giúp dân làng. "
                "Cậu ăn thật nhiều cơm cà để lớn nhanh như thổi, rồi cưỡi ngựa sắt bay lên trời bảo vệ quê hương bình yên."
            ),
            "4-8": (
                "Đời Hùng Vương thứ sáu, giặc Ân sang xâm lược nước ta. Ở làng Phù Đổng có chú bé lên ba tuổi chưa biết nói biết cười, "
                "vậy mà khi nghe sứ giả rao tìm người tài cứu nước, chú bé cất tiếng xin vua đúc cho ngựa sắt, roi sắt và giáp sắt. "
                "Bà con hàng xóm góp gạo nuôi chú bé lớn nhanh như thổi. Khi giặc tới chân núi Trâu, Gióng vươn vai hóa thành tráng sĩ cao lớn, "
                "cưỡi ngựa sắt phun lửa đánh tan quân giặc, đến khi roi sắt gãy liền nhổ cả bụi tre bên đường quật giặc tơi bời rồi bay về trời."
            ),
            "8-12": (
                "Truyền thuyết Thánh Gióng là bản anh hùng ca bất hủ về lòng yêu nước và sức mạnh đoàn kết toàn dân. "
                "Cậu bé làng Phù Đổng mang nguồn gốc kỳ lạ, suốt ba năm không nói cười nhưng khi đất nước lâm nguy đã cất tiếng nói đầu tiên là tiếng gọi cứu nước. "
                "Cả làng góp gạo, góp cà nuôi Gióng thể hiện sức mạnh chung tay của nhân dân. Sau khi đánh tan giặc Ân bằng ngựa sắt và những khóm tre ngà, "
                "Thánh Gióng lên đỉnh núi Sóc Sơn cởi giáp sắt bay về trời, để lại những dấu tích hồ ao và rặng tre vàng óng mãi về sau."
            ),
        },
        "moral": "Yêu quê hương đất nước, chăm ăn ngoan ngoãn để khỏe mạnh và sẵn sàng đoàn kết giúp đỡ mọi người.",
        "questions": ["Gióng ăn nhiều cơm và cà để làm gì vậy con?", "Con có nhớ vũ khí đặc biệt nào Gióng dùng khi roi sắt bị gãy không?"],
    },
    {
        "title": "Cây Tre Trăm Đốt",
        "aliases": ("cay tre tram dot", "khac nhap khac xuat", "cay tre"),
        "tags": ("co tich", "viet nam"),
        "oled_face": "happy",
        "versions": {
            "2-4": (
                "Có anh Khoai hiền lành đi làm chăm chỉ giúp ông phú ông. Nhưng phú ông tham lam đòi anh phải tìm được cây tre có một trăm đốt. "
                "Ông Bụt thương anh Khoai nên dạy câu thần chú kỳ diệu 'Khắc nhập, khắc xuất'. "
                "Nhờ vậy, một trăm khúc tre tự ghép lại thành cây tre dài tít tắp, giúp anh Khoai chiến thắng sự gian dối."
            ),
            "4-8": (
                "Ngày xưa có anh Khoai khỏe mạnh, thật thà đi làm thuê cho nhà phú ông với lời hứa sau ba năm sẽ gả con gái cho. "
                "Đến ngày hẹn, phú ông lật lọng bắt anh vào rừng tìm cho được cây tre có đúng một trăm đốt. "
                "Anh Khoai tìm mãi không thấy liền bật khóc, được Bụt hiện lên bảo chặt đủ một trăm đốt tre rời rồi hô 'Khắc nhập! Khắc nhập!' để nối liền lại, "
                "và hô 'Khắc xuất! Khắc xuất!' để tách rời ra. Nhờ phép màu ấy, phú ông tham lam bị dính luôn vào cây tre và phải giữ đúng lời hứa."
            ),
            "8-12": (
                "Cây tre trăm đốt là câu chuyện ca ngợi đức tính cần cù, trung thực của người lao động và phê phán thói lật lọng, bội tín. "
                "Phú ông bóc lột sức lao động của anh Khoai suốt ba năm rồi đưa ra thử thách tưởng chừng bất khả thi: tìm cây tre một trăm đốt. "
                "Bụt không làm thay mà hướng dẫn anh tự chặt đủ một trăm đốt tre rồi ban câu thần chú 'Khắc nhập - Khắc xuất'. "
                "Khi phú ông còn định tráo trở, chính câu thần chú đã khiến ông ta nếm bài học thích đáng và buộc phải giữ trọn chữ tín."
            ),
        },
        "moral": "Làm người phải giữ lời hứa, thật thà và chăm chỉ; sự tham lam, gian dối sẽ không mang lại kết quả tốt.",
        "questions": ["Con có nhớ hai câu thần chú của ông Bụt là gì không?", "Vì sao phú ông lại bị dính vào cây tre nhỉ?"],
    },
    {
        "title": "Sự Tích Dưa Hấu (Mai An Tiêm)",
        "aliases": ("su tich dua hau", "mai an tiem", "dua hau"),
        "tags": ("truyen thuyet", "viet nam"),
        "oled_face": "happy",
        "versions": {
            "2-4": (
                "Chú Mai An Tiêm và gia đình phải ra sống ở một hòn đảo xa giữa biển. Dù rất vất vả, cả nhà vẫn yêu thương nhau và chăm chỉ làm lụng. "
                "Một hôm, có chú chim nhỏ thả xuống bãi cát những hạt giống lạ. An Tiêm đem trồng và chăm tưới mỗi ngày, mọc ra quả dưa vỏ xanh ruột đỏ ngọt lịm, mát lành!"
            ),
            "4-8": (
                "Mai An Tiêm là con nuôi của vua Hùng, thông minh và tự lập. Vì bị kẻ xấu gièm pha rằng không coi trọng ơn vua, An Tiêm bị đày ra hoang đảo ngoài biển khơi. "
                "Không nản lòng, vợ chồng An Tiêm tự dựng lều, tìm nước ngọt và chăm chỉ trồng trọt. Một ngày, An Tiêm thấy đàn chim từ phương Tây bay qua thả hạt giống lạ lên cát. "
                "Chàng đem gieo trồng thành thứ quả vỏ xanh thẫm, ruột đỏ au, vị ngọt mát giải khát tuyệt vời. Chàng khắc tên mình lên quả thả trôi biển vào đất liền, nhờ vậy vua Hùng hiểu ra sự thật và đón gia đình An Tiêm trở về."
            ),
            "8-12": (
                "Sự tích Mai An Tiêm đề cao ý chí tự lực cánh sinh và tinh thần lạc quan trước nghịch cảnh. "
                "Câu nói nổi tiếng của chàng rằng của cải do chính bàn tay mình làm ra mới bền vững khiến nhà vua thử thách bằng cách đày gia đình chàng ra đảo hoang. "
                "Bằng sự cần cù và óc quan sát, An Tiêm nhân giống thành công thứ quả 'Tây qua' tức dưa hấu ngày nay, mở đường giao thương với thuyền buôn và được minh oan trở về đất liền."
            ),
        },
        "moral": "Không ỷ lại vào người khác; khi gặp khó khăn vẫn kiên trì lao động và lạc quan thì nhất định vượt qua.",
        "questions": ["Quả dưa hấu có vỏ màu gì và ruột màu gì con nhỉ?", "Chú Mai An Tiêm đã làm gì khi bị đưa ra đảo vắng?"],
    },
    {
        "title": "Rùa và Thỏ",
        "aliases": ("rua va tho", "tho va rua"),
        "tags": ("ngu ngon", "dong vat", "ngu ngon"),
        "oled_face": "happy",
        "versions": {
            "2-4": (
                "Bạn Thỏ chạy rất nhanh nên hay khoe khoang, còn bạn Rùa bước từng bước chậm rãi nhưng rất chăm chỉ. "
                "Trong cuộc thi chạy, Thỏ mải ngủ trưa dưới gốc cây vì tưởng mình chắc thắng. "
                "Trong lúc đó, Rùa cứ bước đều từng bước nhỏ và về đích trước tiên!"
            ),
            "4-8": (
                "Một buổi sáng trong khu rừng xanh, Thỏ cậy mình chạy nhanh như gió liền trêu chọc Rùa chậm chạp và rủ Rùa thi chạy tới gốc đa đầu rừng. "
                "Khi xuất phát, Thỏ phóng vút lên bỏ xa Rùa. Nghĩ rằng Rùa còn lâu mới đuổi kịp, Thỏ nằm dài dưới bóng mát ngủ một giấc ngon lành. "
                "Còn Rùa thì chẳng hề bỏ cuộc, cứ miệt mài từng bước, từng bước vượt qua Thỏ đang say ngủ và chạm đích đầu tiên trong tiếng reo hò của muôn loài."
            ),
            "8-12": (
                "Truyện ngụ ngôn Rùa và Thỏ nhắc nhở bài học quý giá về thái độ khiêm tốn và tính kiên trì. "
                "Thỏ sở hữu lợi thế bẩm sinh vượt trội nhưng lại chủ quan, coi thường đối thủ và dừng lại ngủ quên giữa cuộc đua. "
                "Ngược lại, Rùa hiểu rõ giới hạn của mình, không so sánh hay nản chí mà giữ nhịp độ ổn định liên tục cho tới vạch đích, chứng minh 'cần cù bù thông minh'."
            ),
        },
        "moral": "Không được kiêu căng, chủ quan; kiên trì từng bước mỗi ngày sẽ giúp con đạt được mục tiêu.",
        "questions": ["Vì sao bạn Thỏ chạy nhanh hơn mà lại bị thua bạn Rùa?", "Con học được điều gì từ bạn Rùa chăm chỉ?"],
    },
    {
        "title": "Cóc Kiện Trời",
        "aliases": ("coc kien troi", "chu coc"),
        "tags": ("co tich", "dong vat", "viet nam"),
        "oled_face": "awe",
        "versions": {
            "2-4": (
                "Trời lâu ngày không mưa làm cây cối và các bạn thú đều khát nước. Bạn Cóc nhỏ bé nhưng rất dũng cảm liền rủ cua, gấu, cọp, ong và cáo cùng lên trời xin mưa. "
                "Nhờ biết hợp sức thông minh cùng nhau, chú Cóc đã khiến ông Trời đồng ý làm mưa rơi ào ào xuống cánh đồng xanh mát!"
            ),
            "4-8": (
                "Ngày xưa có năm hạn hán kéo dài, ruộng đồng nứt nẻ, muôn loài khốn khổ. Chú Cóc nhỏ bé quyết định lên tận thiên đình kiện Trời. "
                "Trên đường đi, Cóc kết bạn với Cua, Gấu, Cọp, Ong và Cáo. Tới cửa nhà Trời, Cóc phân công rất khéo: Cua nấp vào chum nước, Ong chờ sau cánh cửa, Cáo Gấu Cọp đứng nấp hai bên, còn mình thì nhảy lên đánh trống. "
                "Khi Trời sai thiên lôi và thần sét ra bắt Cóc đều bị cả nhóm hợp sức đánh lui. Cuối cùng Trời phải nhượng bộ, hẹn từ đó hễ Cóc nghiến răng là Trời đổ mưa ngay."
            ),
            "8-12": (
                "Cóc kiện trời là truyện cổ tích đặc sắc ca ngợi trí tuệ, lòng dũng cảm và sức mạnh đoàn kết của những sinh vật tưởng chừng nhỏ bé. "
                "Đối mặt với nạn hạn hán đe dọa sự sống, Cóc không chỉ dám đứng lên đấu tranh mà còn biết tập hợp đồng đội, sắp xếp thế trận tận dụng sở trường riêng của từng loài (Cua kẹp, Ong đốt, Cọp Gấu uy hiếp) "
                "để buộc Ngọc Hoàng phải lắng nghe và ban mưa cứu muôn loài."
            ),
        },
        "moral": "Dù nhỏ bé nhưng nếu dũng cảm, thông minh và biết đoàn kết cùng bạn bè thì việc khó mấy cũng làm được.",
        "questions": ["Bạn Cóc đã rủ những người bạn nào cùng lên kiện Trời?", "Mỗi khi trời sắp mưa, chú Cóc thường làm gì nhỉ?"],
    },
    {
        "title": "Sơn Tinh Thủy Tinh",
        "aliases": ("son tinh thuy tinh", "son tinh", "mi nuong"),
        "tags": ("truyen thuyet", "viet nam"),
        "oled_face": "awe",
        "versions": {
            "2-4": (
                "Vua Hùng chọn chồng cho công chúa Mị Nương và hẹn ai mang lễ vật đến sớm sẽ thắng. "
                "Thần Núi Sơn Tinh thức dậy thật sớm mang voi chín ngà, gà chín cựa, ngựa chín hồng mao đến trước nên đón được công chúa. "
                "Thần Nước Thủy Tinh đến muộn dâng nước lên cao, nhưng Sơn Tinh nâng núi cao hơn để bảo vệ dân làng bình yên."
            ),
            "4-8": (
                "Vua Hùng thứ mười tám có nàng công chúa Mị Nương xinh đẹp. Cả thần núi Sơn Tinh lẫn thần nước Thủy Tinh đều tài giỏi đến cầu hôn. "
                "Vua Hùng bèn ra điều kiện: sáng hôm sau ai mang đủ sính lễ gồm voi chín ngà, gà chín cựa, ngựa chín hồng mao đến trước sẽ được rước dâu. "
                "Sáng sớm tinh mơ, Sơn Tinh đem đủ lễ vật đến trước và rước Mị Nương về núi Tản Viên. Thủy Tinh đến sau tức giận hô mưa gọi gió dâng nước đánh Sơn Tinh, "
                "nhưng nước dâng cao bao nhiêu Sơn Tinh lại dời núi cao hơn bấy nhiêu, cuối cùng Thủy Tinh đành rút quân về biển."
            ),
            "8-12": (
                "Truyền thuyết Sơn Tinh Thủy Tinh lý giải hiện tượng lũ lụt hằng năm ở đồng bằng Bắc Bộ và ca ngợi công cuộc trị thủy kiên cường của người Việt cổ. "
                "Hai vị thần tượng trưng cho sức mạnh núi non vững chãi và thủy triều bão lũ dữ dội. Dù Thủy Tinh năm nào cũng dâng nước trả thù, "
                "nhân dân dưới sự dẫn dắt của Sơn Tinh luôn đắp đê nâng đất cao hơn dòng lũ, khẳng định ý chí chinh phục thiên nhiên."
            ),
        },
        "moral": "Luôn chuẩn bị chu đáo, đúng hẹn và giữ vững ý chí kiên cường trước mọi thử thách khó khăn.",
        "questions": ["Sơn Tinh là thần gì và Thủy Tinh là thần gì hả con?", "Vua Hùng đã yêu cầu những lễ vật đặc biệt nào?"],
    },
    {
        "title": "Sự Tích Bánh Chưng Bánh Dày",
        "aliases": ("banh chung banh day", "lang lieu", "su tich banh chung"),
        "tags": ("truyen thuyet", "tet", "viet nam"),
        "oled_face": "heart",
        "versions": {
            "2-4": (
                "Vua Hùng muốn tìm món ngon nhất dâng tổ tiên ngày Tết. Các anh khác tìm cao lương mỹ vị, còn chàng hoàng tử út Lang Liêu hiền lành dùng hạt gạo trắng thơm làm ra hai loại bánh: "
                "bánh dày tròn như bầu trời và bánh chưng vuông xanh lá dong tượng trưng cho mặt đất. Vua cha khen ngon và chọn Lang Liêu nối ngôi."
            ),
            "4-8": (
                "Về già, vua Hùng thứ sáu muốn truyền ngôi cho người con nào dâng được món ăn ý nghĩa nhất trong lễ Tiên vương. "
                "Các hoàng tử đua nhau lên rừng xuống biển tìm của ngon vật lạ. Riêng Lang Liêu mồ côi mẹ từ nhỏ, sống gần dân làm ruộng nên được thần mách bảo: trong trời đất không gì quý bằng hạt gạo nuôi sống con người. "
                "Chàng dùng gạo nếp trắng giã làm bánh dày hình tròn tượng trưng cho Trời, và gói gạo nếp, đỗ xanh, thịt lợn trong lá dong thành bánh chưng hình vuông tượng trưng cho Đất. "
                "Vua cha nếm thấy thơm ngon lại hàm chứa đạo lý uống nước nhớ nguồn nên truyền ngôi cho Lang Liêu."
            ),
            "8-12": (
                "Sự tích Bánh Chưng Bánh Dày giải thích nguồn gốc phong tục gói bánh ngày Tết cổ truyền của người Việt. "
                "Trong khi các hoàng tử khác tìm sơn hào hải vị đắt đỏ, Lang Liêu chọn chính nông sản quen thuộc của nền văn minh lúa nước: gạo nếp, đậu xanh, lá dong, thịt lợn. "
                "Chiếc bánh dày tròn tượng trưng cho Trời, bánh chưng vuông tượng trưng cho Đất chứa đựng muôn loài, vừa thể hiện lòng hiếu thảo biết ơn cha mẹ, vừa tôn vinh giá trị lao động nông nghiệp."
            ),
        },
        "moral": "Biết trân trọng hạt gạo, công sức người nông dân và luôn hiếu thảo với ông bà, cha mẹ.",
        "questions": ["Bánh chưng hình gì và bánh dày hình gì tượng trưng cho Đất và Trời con nhỉ?", "Lang Liêu đã dùng nguyên liệu quen thuộc nào để làm bánh?"],
    },
    {
        "title": "Chú Cuội Cung Trăng",
        "aliases": ("chu cuoi", "cung trang", "trung thu"),
        "tags": ("co tich", "ngu ngon", "viet nam"),
        "oled_face": "sleepy",
        "versions": {
            "2-4": (
                "Đêm rằm trăng sáng tròn vành vạnh, nhìn lên mặt trăng con sẽ thấy bóng cây đa và chú Cuội đang ngồi. "
                "Chú Cuội có cây đa quý biết chữa bệnh cho mọi người. Một hôm cây đa bỗng bay vút lên trời, chú Cuội níu theo gốc cây và bay lên tận cung trăng êm đềm. "
                "Bây giờ chú Cuội vẫn ngồi ngắm các bạn nhỏ rước đèn ông sao mỗi đêm Trung thu đấy, chúc bé ngủ thật ngon nhé!"
            ),
            "4-8": (
                "Ngày xưa có anh tiều phu tên Cuội tình cờ tìm được cây đa thần có lá chữa lành mọi vết thương. Cuội đào cây đem về trồng trước sân để cứu giúp dân làng. "
                "Chàng dặn vợ tuyệt đối không tưới nước bẩn vào gốc cây, kẻo cây bay mất lên trời. Nhưng một hôm vợ Cuội lỡ quên lời dặn, cây đa liền bật rễ bay bổng lên không trung. "
                "Cuội chạy về kịp nắm lấy rễ cây níu lại, nào ngờ sức cây quá mạnh kéo luôn chú Cuội bay thẳng lên cung trăng. Mỗi đêm trăng rằm tháng Tám, người ta vẫn nhìn lên trăng thấy bóng chú Cuội ngồi dưới gốc đa."
            ),
            "8-12": (
                "Truyện cổ tích Chú Cuội cung trăng gắn liền với đêm hội Trăng Rằm Trung thu của thiếu nhi Việt Nam. "
                "Khởi đầu từ tấm lòng nhân hậu cứu mẹ hổ con và phát hiện cây thuốc quý cứu người, Cuội luôn dặn giữ gìn gốc cây đa sạch sẽ linh thiêng. "
                "Vì sơ suất của người vợ mà cây đa bật gốc bay lên mặt trăng, kéo theo chú Cuội mãi mãi ở lại trên đó, gợi nhắc mọi người nhớ giữ lời hứa và nâng niu thiên nhiên."
            ),
        },
        "moral": "Nhớ giữ lời dặn của người lớn, biết yêu thương giúp đỡ mọi người và gìn giữ cây xanh.",
        "questions": ["Khi nhìn lên mặt trăng tròn đêm Trung thu, con tưởng tượng thấy gì?", "Vì sao cây đa lại bay lên cung trăng?"],
    },
    {
        "title": "Ăn Khế Trả Vàng",
        "aliases": ("an khe tra vang", "cay khe", "qua khe"),
        "tags": ("co tich", "viet nam"),
        "oled_face": "happy",
        "versions": {
            "2-4": (
                "Hai anh em được chia nhà, người anh tham lam lấy hết ruộng vườn, chỉ chừa cho em một cây khế ngọt. "
                "Người em hiền lành chăm tưới cho cây khế sai trĩu quả. Có chú chim thần to lớn bay tới ăn khế rồi chở người em đi lấy vàng vừa đủ chiếc túi ba gang. "
                "Người anh tham lam may túi to quá nên bị rơi xuống biển sâu."
            ),
            "4-8": (
                "Ngày xưa có hai anh em nhà kia, cha mẹ mất sớm. Người anh tham lam chiếm hết tài sản, chỉ chia cho người em túp lều nhỏ và cây khế trước sân. "
                "Người em không oán trách, ngày ngày chăm cây khế ra quả chín vàng. Một hôm có con chim lạ lớn bay đến ăn khế và nói: 'Ăn một quả, trả cục vàng, may túi ba gang, mang đi mà đựng'. "
                "Người em thật thà may đúng chiếc túi ba gang, được chim chở ra đảo lấy vừa đủ vàng và sống cuộc đời sung túc hay giúp người nghèo. Người anh nghe chuyện đòi đổi gia tài lấy cây khế, rồi may hẳn túi mười hai gang nên nặng quá làm chim không bay nổi, hất anh ta rơi xuống biển."
            ),
            "8-12": (
                "Ăn khế trả vàng là bài học sâu sắc về lòng nhân hậu đối lập với thói tham lam vô độ. "
                "Người em chấp nhận phần thiệt thòi, chăm chỉ lao động và tuân thủ đúng lời hẹn với chim thần bằng chiếc túi ba gang vừa vặn, sau đó còn dùng của cải giúp đỡ xóm giềng. "
                "Trái lại, người anh ích kỷ đã bội bạc tình thân lại còn tham lam may túi mười hai gang, cuối cùng tự chuốc lấy hậu quả vì chính lòng tham của mình."
            ),
        },
        "moral": "Sống thật thà, biết đủ và yêu thương anh em; tham lam quá mức sẽ tự làm hại bản thân.",
        "questions": ["Chú chim thần đã dặn may chiếc túi mấy gang con nhỉ?", "Vì sao người anh lại bị rơi xuống biển?"],
    },
    {
        "title": "Sọ Dừa",
        "aliases": ("so dua", "truyen so dua"),
        "tags": ("co tich", "viet nam"),
        "oled_face": "heart",
        "versions": {
            "2-4": (
                "Có cậu bé sinh ra tròn xoe như quả dừa nhưng rất ngoan ngoãn, thông minh và thổi sáo cực hay. "
                "Cậu giúp mẹ chăn bò béo tốt, lại được cô con gái út hiền hậu của phú ông yêu thương. "
                "Cuối cùng cậu hóa thành chàng trai khôi ngô, đỗ trạng nguyên và sống hạnh phúc bên vợ hiền."
            ),
            "4-8": (
                "Ngày xưa hai vợ chồng nghèo mãi mới sinh được một cậu bé không có chân tay, mình mẩy tròn lăn như quả dừa nên đặt tên là Sọ Dừa. "
                "Dù vậy, Sọ Dừa rất thương mẹ, xin đi chăn bò thuê cho phú ông. Lạ thay, đàn bò của Sọ Dừa con nào cũng béo múp nhờ tiếng sáo du dương của chàng. "
                "Trong ba cô con gái nhà phú ông, hai cô chị kiêu kỳ hay hắt hủi, chỉ có cô út hiền hậu đối xử tử tế và nhận ra Sọ Dừa vốn là chàng trai khôi ngô. "
                "Hai người kết duyên, Sọ Dừa học hành đỗ Trạng nguyên và cùng cô út vượt qua mưu mô của hai cô chị."
            ),
            "8-12": (
                "Truyện cổ tích Sọ Dừa gửi gắm thông điệp không nên đánh giá con người qua vẻ bề ngoài. "
                "Sinh ra trong hình hài dị biệt, Sọ Dừa vẫn tự lập lao động, chăm chỉ học hành và tỏa sáng bằng tài năng cùng tấm lòng hiếu thảo. "
                "Cô út nhà phú ông biết nhìn vào phẩm chất bên trong nên tìm thấy hạnh phúc xứng đáng, còn hai cô chị hám danh, độc ác phải bỏ đi vì xấu hổ."
            ),
        },
        "moral": "Đừng bao giờ chê bai ngoại hình người khác; vẻ đẹp thật sự nằm ở tấm lòng tốt bụng và sự chăm chỉ.",
        "questions": ["Trong ba cô con gái nhà phú ông, ai là người tốt bụng nhất với Sọ Dừa?", "Con nhớ bài học gì từ câu chuyện Sọ Dừa?"],
    },
    {
        "title": "Sự Tích Bó Đũa",
        "aliases": ("bo dua", "su tich bo dua", "cau chuyen bo dua"),
        "tags": ("ngu ngon", "gia dinh", "ngu ngon"),
        "oled_face": "sleepy",
        "versions": {
            "2-4": (
                "Có một gia đình có nhiều anh em nhưng thỉnh thoảng lại cãi nhau. Người cha cầm một bó đũa đưa cho các con bẻ nhưng chẳng ai bẻ gãy nổi. "
                "Khi tháo bó đũa ra từng chiếc một, ai cũng bẻ gãy dễ dàng. Từ đó các anh em hiểu ra: đoàn kết yêu thương nhau sẽ thật khỏe mạnh!"
            ),
            "4-8": (
                "Ngày xưa có một người cha có đông con nhưng các con lớn lên lại hay tị nạnh, cãi vã không hòa thuận. "
                "Một hôm, người cha đặt một bó đũa buộc chặt lên bàn và bảo ai bẻ gãy được cả bó sẽ thưởng túi tiền. Cả năm người con thay nhau bẻ hết sức vẫn không gãy nổi chiếc nào. "
                "Người cha bèn cởi dây, rút từng chiếc đũa ra và bẻ gãy tách tách rất nhẹ nhàng. Ông nhẹ nhàng bảo: chia rẽ thì yếu ớt như chiếc đũa lẻ, còn đoàn kết yêu thương nhau thì không ai thắng nổi."
            ),
            "8-12": (
                "Câu chuyện Bó đũa là ngụ ngôn kinh điển về sức mạnh của sự đoàn kết trong gia đình và tập thể. "
                "Bằng thực nghiệm trực quan dễ hiểu — bẻ cả bó đũa không gãy nhưng bẻ từng chiếc lại gãy ngay — người cha đã giúp các con tự nhận ra giá trị của tình thân, sự nhường nhịn và đồng lòng."
            ),
        },
        "moral": "Anh chị em và bạn bè phải yêu thương, đùm bọc, đoàn kết với nhau thì mới mạnh mẽ.",
        "questions": ["Vì sao bẻ từng chiếc đũa thì dễ gãy mà bẻ cả bó đũa lại không gãy?", "Ở nhà con có hay chia sẻ đồ chơi và nhường nhịn mọi người không?"],
    },
]


async def _fetch_story_from_wiki(topic: str) -> str | None:
    q_clean = (topic or "").strip()
    if not q_clean:
        return None
    cache_key = f"story_wiki:{_norm_vi(q_clean)}"
    cached = _get_cached(cache_key, ttl_sec=3600)
    if cached:
        return cached
    try:
        async with httpx.AsyncClient(timeout=5.0, headers=WIKI_HEADERS, follow_redirects=True) as client:
            rw = await client.get(
                "https://vi.wikipedia.org/w/api.php",
                params={"action": "query", "list": "search", "srsearch": f"{q_clean} truyện cổ tích", "format": "json", "srlimit": 2},
            )
            hits = ((rw.json() or {}).get("query") or {}).get("search") or []
            if not hits:
                rw = await client.get(
                    "https://vi.wikisource.org/w/api.php",
                    params={"action": "query", "list": "search", "srsearch": q_clean, "format": "json", "srlimit": 2},
                )
                hits = ((rw.json() or {}).get("query") or {}).get("search") or []
            if not hits:
                return None
            title = hits[0].get("title", "")
            enc = urllib.parse.quote(title.replace(" ", "_"), safe="")
            rs = await client.get(f"https://vi.wikipedia.org/api/rest_v1/page/summary/{enc}")
            if rs.status_code == 200 and (rs.json() or {}).get("extract"):
                extract = re.sub(r"\[\d+\]", "", rs.json()["extract"]).strip()
                res = (
                    f"Truyện '{title}' (tham khảo từ Wikipedia Tiếng Việt):\n"
                    f"{extract[:750]}\n\n"
                    "Bài học gợi ý: Hãy sống thật thà, nhân hậu và biết quan tâm đến mọi người xung quanh.\n"
                    "Câu hỏi cho bé: Con thấy nhân vật chính trong câu chuyện này có điểm nào đáng khen nhất?"
                )
                return _set_cached(cache_key, res)
    except Exception:
        return None
    return None


async def tool_kids_storytelling(topic: Any = "", age_group: Any = "4-8") -> str:
    t_raw = (str(topic) if topic is not None else "").strip()
    t_norm = _norm_vi(t_raw)
    age_str = (str(age_group) if age_group is not None else "4-8").strip() or "4-8"
    age_raw = _norm_vi(age_str)

    if any(k in age_raw for k in ("2 4", "24", "mam non", "nho", "2 tuoi", "3 tuoi", "4 tuoi")) and "4 8" not in age_raw:
        age_key, age_label = "2-4", "2–4 tuổi (ngắn gọn, dịu dàng)"
    elif any(k in age_raw for k in ("8 12", "812", "lon", "tieu hoc lon", "9", "10", "11", "12")):
        age_key, age_label = "8-12", "8–12 tuổi (chi tiết, sâu sắc)"
    else:
        m_age = re.search(r"\b(\d{1,2})\b", age_raw)
        if m_age and int(m_age.group(1)) <= 3:
            age_key, age_label = "2-4", "2–4 tuổi (ngắn gọn, dịu dàng)"
        elif m_age and int(m_age.group(1)) >= 9:
            age_key, age_label = "8-12", "8–12 tuổi (chi tiết, sâu sắc)"
        else:
            age_key, age_label = "4-8", "4–8 tuổi (cổ tích sinh động)"

    is_bedtime = any(k in t_norm for k in ("ngu", "bedtime", "buoi toi", "ru ngu"))
    chosen: dict[str, Any] | None = None

    if not t_norm or t_norm in ("ngau nhien", "bat ky", "random", "ke chuyen"):
        chosen = random.choice(_KIDS_STORIES)
    elif is_bedtime:
        bedtime_pool = [s for s in _KIDS_STORIES if s["oled_face"] in ("sleepy", "heart")]
        chosen = random.choice(bedtime_pool or _KIDS_STORIES)
    else:
        for st in _KIDS_STORIES:
            st_title = _norm_vi(st["title"])
            if (
                t_norm == st_title
                or (len(t_norm) >= 2 and (t_norm in st_title or st_title in t_norm))
                or any(a == t_norm or (len(t_norm) >= 2 and (a in t_norm or t_norm in a)) for a in st["aliases"])
            ):
                chosen = st
                break

    if chosen is None:
        wiki_story = await _fetch_story_from_wiki(t_raw)
        if wiki_story:
            return wiki_story
        avail = ", ".join(s["title"] for s in _KIDS_STORIES[:6])
        return (
            f"Hiện chưa tìm thấy truyện '{t_raw}' trong kho truyện cổ tích. "
            f"Bé có thể chọn các truyện quen thuộc rất hay như: {avail} (hoặc nói 'kể chuyện ngủ ngon')."
        )

    body = chosen["versions"][age_key]
    q_lines = "\n".join(f"• {q}" for q in chosen["questions"])
    return (
        f"Kể chuyện cho bé ({age_label}) — {chosen['title']}:\n\n"
        f"{body}\n\n"
        f"Bài học ý nghĩa: {chosen['moral']}\n"
        f"Câu hỏi tương tác cùng bé:\n{q_lines}"
    )


# ---------------------------------------------------------------------------
# 26. COOKING INSTRUCTOR (DẠY NẤU ĂN)
# ---------------------------------------------------------------------------
_VN_RECIPES: list[dict[str, Any]] = [
    {
        "name": "Phở bò Hà Nội",
        "aliases": ("pho bo", "pho ha noi", "pho"),
        "prep_time": "25 phút",
        "cook_time": "90 phút (hầm xương)",
        "servings": "4 tô",
        "tokens": ("thit bo", "banh pho", "xuong bo", "hanh tay", "gung", "que", "hoi", "thao qua", "hanh la"),
        "ingredients_text": "500g bắp/nạm bò, 1kg xương ống bò, 500g bánh phở tươi, 1 củ hành tây, 1 củ gừng, hoa hồi, quế thanh, thảo quả, hành lá, rau mùi, nước mắm, muối.",
        "steps": [
            "Bước 1 (Sơ chế & chần xương): Rửa sạch xương bò, đun sôi 3 phút với chút muối rồi đổ bỏ nước đầu để nước dùng trong không hôi.",
            "Bước 2 (Nướng thơm gia vị): Nướng hành tây, gừng cho xém vỏ, cạo sạch vỏ cháy; rang thơm hoa hồi, quế, thảo quả ở lửa nhỏ 2 phút rồi cho vào túi lọc.",
            "Bước 3 (Ninh nước dùng): Hầm xương với 2,5 lít nước ở lửa nhỏ liu riu 60–90 phút, hớt bọt kỹ, nêm nước mắm và đường phèn vừa ăn.",
            "Bước 4 (Trình bày & thưởng thức): Chần bánh phở qua nước sôi 15 giây, xếp thịt bò thái mỏng lên trên, rắc hành lá và chan nước dùng đang sôi sùng sục.",
        ],
        "tip": "Không đậy kín nắp khi ninh xương và luôn giữ lửa liu riu để nước phở trong vắt, ngọt thanh.",
    },
    {
        "name": "Bún chả Hà Nội",
        "aliases": ("bun cha", "bun cha ha noi"),
        "prep_time": "20 phút",
        "cook_time": "20 phút",
        "servings": "3–4 phần",
        "tokens": ("thit ba chi", "thit bam", "thit heo", "bun", "nuoc mam", "du du", "ca rot", "toi", "ot", "rau song"),
        "ingredients_text": "400g thịt ba chỉ, 300g thịt nạc vai băm, 600g bún tươi, đu đủ xanh, cà rốt, hành tím, tỏi, nước mắm ngon, đường, giấm, hạt tiêu, rau sống.",
        "steps": [
            "Bước 1 (Ướp thịt): Ướp thịt ba chỉ thái miếng và thịt băm nặn viên với hành tỏi băm, nước mắm, chút nước hàng, mật ong và tiêu trong 30 phút.",
            "Bước 2 (Làm đồ chua): Thái mỏng đu đủ xanh, cà rốt, bóp nhẹ chút muối rồi rửa sạch, ngâm hỗn hợp giấm đường tỏi ớt 15 phút.",
            "Bước 3 (Nướng chả): Nướng thịt trên than hoa hoặc nồi chiên không dầu ở 180°C trong 12–15 phút (lật giữa chừng) cho vàng xém cạnh thơm lừng.",
            "Bước 4 (Pha nước chấm): Đun ấm hỗn hợp tỷ lệ 1 nước mắm : 1 đường : 1 giấm : 4 nước lọc, thả thịt nướng và đồ chua vào bát, ăn kèm bún và rau sống.",
        ],
        "tip": "Thêm 1 thìa dầu hào và chút mật ong khi ướp giúp chả mềm ẩm, không bị khô khi nướng.",
    },
    {
        "name": "Thịt kho tàu (Thịt kho trứng)",
        "aliases": ("thit kho tau", "thit kho trung", "thit kho"),
        "prep_time": "20 phút",
        "cook_time": "45 phút",
        "servings": "4 người",
        "tokens": ("thit ba chi", "thit heo", "trung vit", "trung ga", "nuoc dua", "nuoc mam", "hanh tim", "toi", "duong"),
        "ingredients_text": "600g thịt ba chỉ ngon, 6 quả trứng gà/vịt luộc bóc vỏ, 400ml nước dừa tươi, hành tím, tỏi băm, nước mắm, đường, hạt tiêu.",
        "steps": [
            "Bước 1 (Ướp thịt): Thái thịt miếng vuông 4cm, ướp với 2 thìa nước mắm, 1 thìa đường, hành tỏi băm và tiêu trong 25 phút.",
            "Bước 2 (Thắng nước màu): Đun 2 thìa đường với chút nước ở lửa nhỏ tới khi chuyển màu cánh gián đẹp mắt thì tắt bếp, thêm ít nước ấm.",
            "Bước 3 (Xào săn & kho): Xào săn thịt ở lửa vừa 4 phút rồi đổ nước màu và nước dừa tươi ngập mặt thịt, đun sôi rồi hạ lửa nhỏ.",
            "Bước 4 (Cho trứng & hoàn thành): Kho liu riu 30 phút cho thịt mềm trong, thả trứng đã luộc vào kho thêm 12–15 phút cho thấm vị rồi tắt bếp.",
        ],
        "tip": "Không nêm muối quá sớm và dùng nước dừa tươi giúp thịt có màu hổ phách óng ả, vị béo mềm tự nhiên.",
    },
    {
        "name": "Canh chua cá lóc miền Nam",
        "aliases": ("canh chua ca loc", "canh chua ca", "canh chua"),
        "prep_time": "15 phút",
        "cook_time": "15 phút",
        "servings": "4 người",
        "tokens": ("ca loc", "ca", "ca chua", "thom", "dua", "me", "bac ha", "dau bap", "gia do", "ngo gai", "rau om"),
        "ingredients_text": "1 con cá lóc 600g cắt khúc, 2 quả cà chua, 1/4 quả thơm (dứa), 50g me chua, dọc mùng (bạc hà), đậu bắp, giá đỗ, ngò gai, rau om, tỏi phi, nước mắm.",
        "steps": [
            "Bước 1 (Sơ chế): Rửa cá lóc với muối và chanh cho sạch nhớt; dầm me với nước ấm lọc lấy nước cốt; thái múi cau cà chua, cắt lát thơm và đậu bắp.",
            "Bước 2 (Nấu nước dùng): Phi thơm tỏi với chút dầu ăn, cho nửa phần cà chua vào xào tạo màu rồi đổ 1,2 lít nước và nước cốt me vào đun sôi.",
            "Bước 3 (Nấu cá): Nước sôi lớn thì thả cá vào nấu lửa vừa 7–8 phút cho cá chín tới (không đảo mạnh tránh nát cá), nêm đường, muối, nước mắm cân bằng chua ngọt.",
            "Bước 4 (Hoàn thiện): Cho thơm, đậu bắp, bạc hà sôi 2 phút rồi tắt bếp, thả giá đỗ, ngò gai, rau om và rắc tỏi phi lên trên.",
        ],
        "tip": "Thả cá lúc nước thật sôi giúp thịt cá săn chắc không tanh; giá đỗ cho vào sau cùng để giữ độ giòn.",
    },
    {
        "name": "Cá kho tộ",
        "aliases": ("ca kho to", "ca kho"),
        "prep_time": "15 phút",
        "cook_time": "30 phút",
        "servings": "3–4 người",
        "tokens": ("ca loc", "ca basa", "ca", "thit ba chi", "nuoc mam", "duong", "ot", "hanh la", "tieu"),
        "ingredients_text": "500g cá lóc hoặc cá basa cắt khúc, 100g thịt ba chỉ (tùy thích), 3 thìa nước mắm, 2 thìa đường, hành tím, ớt, hành lá, tiêu xay.",
        "steps": [
            "Bước 1 (Ướp cá): Rửa sạch cá với muối, để ráo rồi ướp với nước mắm, hành tím băm, tiêu, chút đường trong 20 phút cho chắc thịt.",
            "Bước 2 (Làm nước hàng): Thắng đường với 1 thìa dầu ăn tới màu cánh gián, lót vài lát thịt ba chỉ dưới đáy nồi đất (tộ) rồi xếp cá lên.",
            "Bước 3 (Kho lửa nhỏ): Đổ nước ướp và thêm nửa bát nước sôi (hoặc nước dừa) xâm xấp mặt cá, đun sôi rồi hạ lửa liu riu 20–25 phút.",
            "Bước 4 (Sốt sánh): Khi nước kho sánh lại sền sệt, thêm ớt trái, hành lá cắt khúc và rắc nhiều tiêu đen trước khi tắt bếp.",
        ],
        "tip": "Dùng nước nóng châm vào khi kho giúp cá không bị tanh và giữ được độ săn bóng.",
    },
    {
        "name": "Trứng chiên thịt bằm hành lá (hoặc trứng chiên cà chua)",
        "aliases": ("trung chien", "trung ran", "trung chien ca chua", "trung sot ca chua"),
        "prep_time": "5 phút",
        "cook_time": "7 phút",
        "servings": "2–3 người",
        "tokens": ("trung", "trung ga", "hanh la", "ca chua", "thit bam", "nuoc mam"),
        "ingredients_text": "3–4 quả trứng gà, 2 nhánh hành lá thái nhỏ (có thể thêm 100g thịt băm hoặc 2 quả cà chua), 1 thìa nước mắm, chút tiêu.",
        "steps": [
            "Bước 1 (Đánh trứng): Đập trứng vào tô, thêm hành lá, 1 thìa nhỏ nước mắm, chút tiêu và 1 thìa nước lọc (giúp trứng bông xốp), đánh đều.",
            "Bước 2 (Xào nhân nếu có): Nếu dùng thịt băm hoặc cà chua, phi thơm hành tím rồi xào chín nhân ở lửa vừa 3 phút trước.",
            "Bước 3 (Chiên trứng): Làm nóng chảo với 1,5 thìa dầu ăn ở lửa vừa, đổ trứng vào láng đều mặt chảo 2–3 phút tới khi mặt dưới vàng xốp.",
            "Bước 4 (Hoàn thành): Gấp đôi hoặc lật mặt chiên thêm 1 phút cho chín thơm rồi cắt miếng vừa ăn.",
        ],
        "tip": "Cho 1 thìa nước lọc hoặc vài giọt nước cốt chanh khi đánh trứng sẽ giúp trứng chiên mềm mịn và phồng xốp hơn.",
    },
    {
        "name": "Rau muống xào tỏi",
        "aliases": ("rau muong xao toi", "rau muong xao"),
        "prep_time": "10 phút",
        "cook_time": "5 phút",
        "servings": "3 người",
        "tokens": ("rau muong", "toi", "dau an", "dau hao", "nuoc mam"),
        "ingredients_text": "1 bó rau muống non (400g), 1 củ tỏi đập dập băm vừa, dầu ăn, hạt nêm/dầu hào, vài giọt nước cốt chanh hoặc đá lạnh.",
        "steps": [
            "Bước 1 (Nhặt & chần rau): Nhặt rau muống bỏ lá già, rửa sạch. Đun sôi nồi nước với chút muối, chần rau nhanh 45 giây rồi vớt ngay vào tô nước lạnh để giữ màu xanh mướt.",
            "Bước 2 (Phi tỏi): Đun nóng chảo với 2 thìa dầu ăn ở lửa lớn, cho nửa lượng tỏi vào phi thơm vàng.",
            "Bước 3 (Xào lửa lớn): Vớt rau thật ráo, đổ vào chảo đảo nhanh tay ở lửa lớn trong 90 giây, nêm dầu hào và hạt nêm.",
            "Bước 4 (Dậy mùi): Cho phần tỏi đập dập còn lại vào đảo thêm 15 giây rồi tắt bếp cho ra đĩa ngay.",
        ],
        "tip": "Chia tỏi làm 2 lần (phi trước + cho vào sau cùng) và xào nhanh lửa lớn giúp rau giòn xanh không bị thâm.",
    },
    {
        "name": "Bánh mì ốp la & pate nóng giòn",
        "aliases": ("banh mi", "banh mi op la", "banh mi thit"),
        "prep_time": "5 phút",
        "cook_time": "6 phút",
        "servings": "2 ổ",
        "tokens": ("banh mi", "trung", "pate", "xuc xich", "dua leo", "ca chua", "rau mui", "nuoc tuong"),
        "ingredients_text": "2 ổ bánh mì giòn, 2 quả trứng gà, 2 thìa pate gan, dưa leo, cà chua, rau mùi (ngò rí), nước tương, tương ớt, chút bơ.",
        "steps": [
            "Bước 1 (Làm nóng bánh): Nướng sơ bánh mì trên chảo khô hoặc nồi chiên không dầu 160°C trong 2 phút cho vỏ giòn rụm.",
            "Bước 2 (Ốp la trứng): Đun chảy chút bơ/dầu ăn ở lửa nhỏ, đập trứng vào chiên 2–3 phút giữ lòng đào, rắc chút tiêu muối.",
            "Bước 3 (Làm nóng pate): Áp chảo nhẹ pate và xúc xích (nếu có) trong 1 phút cho dậy mùi thơm.",
            "Bước 4 (Kẹp bánh): Rạch dọc ổ bánh mì, phết pate, xếp dưa leo, cà chua, trứng ốp la, rau mùi và rưới nước tương, tương ớt.",
        ],
        "tip": "Chiên trứng ốp la ở lửa nhỏ đậy nắp 1 phút giúp mặt trên chín đều mà lòng đỏ vẫn sánh dẻo.",
    },
    {
        "name": "Gỏi cuốn tôm thịt",
        "aliases": ("goi cuon", "goi cuon tom thit"),
        "prep_time": "20 phút",
        "cook_time": "15 phút",
        "servings": "10–12 cuốn",
        "tokens": ("tom", "thit ba chi", "banh trang", "bun", "rau song", "xa lach", "he", "tuong den", "lac"),
        "ingredients_text": "300g tôm tươi, 300g thịt ba chỉ, 1 gói bánh tráng mỏng, 300g bún tươi, xà lách, rau thơm, lá hẹ, dưa leo, tương đen/mắm nêm, lạc rang.",
        "steps": [
            "Bước 1 (Luộc thịt & tôm): Luộc thịt ba chỉ với chút muối hành tím 15 phút rồi ngâm nước nguội thái lát mỏng; luộc tôm với chút rượu/gừng 3 phút cho đỏ đẹp rồi bóc vỏ chẻ đôi.",
            "Bước 2 (Chuẩn bị rau): Rửa sạch xà lách, rau thơm, hẹ cắt khúc, dưa leo bỏ ruột thái thanh dài.",
            "Bước 3 (Cuốn gỏi): Làm ẩm nhẹ bánh tráng, xếp xà lách, bún, thịt, dưa leo lên phần dưới, cuộn nửa vòng rồi đặt 2 nửa tôm và nhánh hẹ ló ra ngoài, gấp hai mép và cuốn chặt tay.",
            "Bước 4 (Pha nước chấm): Phi thơm tỏi với tương đen, chút bơ đậu phộng và nước lọc cho sánh mịn, rắc lạc rang giã dập.",
        ],
        "tip": "Không nhúng bánh tráng quá ướt để tránh bị rách, chỉ cần thoa nhẹ nước lọc lên mặt bánh.",
    },
    {
        "name": "Cơm tấm sườn nướng bì chả",
        "aliases": ("com tam", "suon nuong", "com suon"),
        "prep_time": "30 phút",
        "cook_time": "20 phút",
        "servings": "3 đĩa",
        "tokens": ("suon heo", "thit suon", "gao tam", "nuoc mam", "mat ong", "sa", "hanh la", "ca chua", "dua leo"),
        "ingredients_text": "500g sườn cốt lết có mỡ, 2 chén gạo tấm, 2 thìa mật ong, sả băm, tỏi, hành tím, dầu hào, nước mắm, sữa đặc, hành lá làm mỡ hành.",
        "steps": [
            "Bước 1 (Dần & ướp sườn): Dùng sống dao dần nhẹ miếng sườn cho mềm, khứa nhẹ viền mỡ để không cong, ướp sả tỏi vắt nước cốt + mật ong + sữa đặc + dầu hào + nước mắm 45 phút.",
            "Bước 2 (Nấu cơm & mỡ hành): Vo gạo tấm nấu vừa nước để hạt tơi; đun nóng dầu rồi dội vào bát hành lá thái nhỏ thêm xíu muối tạo mỡ hành xanh.",
            "Bước 3 (Nướng sườn): Nướng sườn trên than hoa hoặc nồi chiên không dầu 180°C khoảng 14–16 phút, giữa chừng phết thêm nước sốt ướp cho bóng mọng.",
            "Bước 4 (Pha mắm ngọt): Đun 1 mắm : 1 đường : 1,5 nước cho hơi sánh rồi thêm tỏi ớt băm, bày cơm tấm, sườn nướng, mỡ hành và đồ chua.",
        ],
        "tip": "Chỉ dùng nước cốt hành tỏi sả (bỏ xác) khi ướp sườn để lúc nướng miếng sườn vàng óng, không bị cháy đen.",
    },
    {
        "name": "Gà kho gừng sả đậm đà",
        "aliases": ("ga kho gung", "ga kho sa", "ga kho"),
        "prep_time": "15 phút",
        "cook_time": "25 phút",
        "servings": "3–4 người",
        "tokens": ("thit ga", "ga", "gung", "sa", "nuoc mam", "hanh tim", "ot", "tieu"),
        "ingredients_text": "600g thịt gà chặt miếng vừa ăn, 1 củ gừng tươi thái sợi, 2 cây sả băm, hành tím, nước mắm, đường, hạt nêm, tiêu.",
        "steps": [
            "Bước 1 (Sơ chế & ướp gà): Chà xát gà với muối gừng rửa sạch, ướp 2 thìa nước mắm, 1 thìa đường, nửa phần gừng sợi, sả băm và tiêu trong 20 phút.",
            "Bước 2 (Xào săn): Phi thơm hành tím và sả với 1,5 thìa dầu ăn, đổ gà vào đảo lửa lớn 5 phút cho thịt săn và vàng nhẹ cạnh.",
            "Bước 3 (Kho thấm vị): Hạ lửa vừa, thêm 1/3 bát nước nóng kho 15 phút cho nước cạn sánh lại.",
            "Bước 4 (Hoàn thiện): Cho nốt gừng thái sợi còn lại và vài lát ớt vào đảo đều 2 phút rồi tắt bếp.",
        ],
        "tip": "Cho gừng làm hai lần (lần đầu để khử mùi thấm thịt, lần cuối để giữ mùi thơm cay nồng tươi mới).",
    },
    {
        "name": "Canh bí đỏ thịt bằm bổ dưỡng",
        "aliases": ("canh bi do", "bi do thit bam"),
        "prep_time": "10 phút",
        "cook_time": "15 phút",
        "servings": "4 người",
        "tokens": ("bi do", "thit bam", "hanh la", "ngo gai", "hanh tim"),
        "ingredients_text": "400g bí đỏ gọt vỏ cắt miếng vừa ăn, 150g thịt nạc băm, hành tím, hành lá, ngò gai, hạt nêm, nước mắm, tiêu.",
        "steps": [
            "Bước 1 (Ướp & xào thịt): Ướp thịt băm với hành tím băm, chút hạt nêm và tiêu 5 phút rồi xào thơm trên nồi với 1 thìa dầu ăn.",
            "Bước 2 (Nấu nước dùng): Đổ 1 lít nước vào nồi thịt xào đun sôi, hớt bọt cho nước canh trong.",
            "Bước 3 (Nấu bí): Thả bí đỏ vào nấu lửa vừa 10–12 phút tới khi bí chín bở mềm nhưng chưa nát.",
            "Bước 4 (Nêm nếm): Nêm 1 thìa nước mắm cho thơm, thả hành lá và ngò gai thái nhỏ rồi tắt bếp.",
        ],
        "tip": "Chọn bí đỏ hồ lô vỏ sần cứng cuống tươi thì nấu canh sẽ rất bở và ngọt tự nhiên.",
    },
    {
        "name": "Đậu hũ sốt cà chua (Đậu phụ sốt cà)",
        "aliases": ("dau hu sot ca chua", "dau phu sot ca chua", "dau sot ca", "dau hu"),
        "prep_time": "10 phút",
        "cook_time": "12 phút",
        "servings": "3 người",
        "tokens": ("dau hu", "dau phu", "ca chua", "hanh la", "hanh tim", "nuoc mam"),
        "ingredients_text": "3 bìa đậu hũ trắng, 3 quả cà chua chín, hành tím, hành lá, dầu ăn, nước mắm (hoặc nước tương nếu ăn chay), đường.",
        "steps": [
            "Bước 1 (Chiên đậu): Thái đậu thành miếng vuông vừa ăn, chiên vàng đều hai mặt ở lửa vừa (khoảng 5 phút) rồi vớt ra giấy thấm dầu.",
            "Bước 2 (Làm sốt cà chua): Phi thơm hành tím, cho cà chua thái nhỏ với 1/3 thìa muối xào nhuyễn, thêm nửa bát nước lọc nấu sánh.",
            "Bước 3 (Rim đậu): Nêm nước mắm, chút đường cân vị chua rồi thả đậu chiên vào rim lửa nhỏ 5 phút cho sốt bám đều quanh miếng đậu.",
            "Bước 4 (Hoàn thiện): Rắc hành lá thái nhỏ và chút tiêu xay lên trên, ăn nóng với cơm trắng.",
        ],
        "tip": "Chạm nhẹ chút muối vào dầu khi chiên giúp đậu không bị bắn dầu và giòn vàng hơn.",
    },
    {
        "name": "Thịt bò xào rau củ (Bông cải / Hành tây / Cà rốt)",
        "aliases": ("bo xao", "thit bo xao", "bo xao rau cu"),
        "prep_time": "15 phút",
        "cook_time": "6 phút",
        "servings": "3 người",
        "tokens": ("thit bo", "bong cai", "ca rot", "hanh tay", "toi", "dau hao"),
        "ingredients_text": "300g thịt bò thăn thái mỏng, 1 bông cải xanh (hoặc ớt chuông, cần tỏi tây), 1/2 củ cà rốt, 1/2 củ hành tây, tỏi băm, dầu hào, hạt tiêu.",
        "steps": [
            "Bước 1 (Ướp bò mềm): Ướp thịt bò thái mỏng ngang thớ với 1 thìa dầu hào, tỏi băm, tiêu và 1 thìa dầu ăn (dầu ăn giữ bò mềm mọng) trong 15 phút.",
            "Bước 2 (Chần sơ rau củ): Chần bông cải và cà rốt trong nước sôi 1 phút rồi xả nước nguội cho giòn xanh.",
            "Bước 3 (Xào bò lửa lớn): Đun chảo thật nóng với tỏi, xào nhanh thịt bò ở lửa lớn 90 giây tới khi vừa tái chín tới thì trút ra đĩa riêng.",
            "Bước 4 (Xào hợp): Xào rau củ và hành tây với chút dầu hào 2 phút, trút thịt bò trở lại đảo nhanh 20 giây rồi tắt bếp ngay.",
        ],
        "tip": "Thịt bò phải thái ngang thớ, xào riêng trên lửa lớn thật nhanh để không bị ra nước và không bị dai.",
    },
]


def _tokenize_ingredients(raw_ing: Any) -> list[str]:
    if isinstance(raw_ing, (list, tuple)):
        raw_str = ", ".join(str(x) for x in raw_ing if x is not None)
    else:
        raw_str = str(raw_ing) if raw_ing is not None else ""
    parts = re.split(r"[,;/\n]+", raw_str)
    tokens: list[str] = []
    for p in parts:
        np = _norm_vi(p)
        if not np:
            continue
        for sub in re.split(r"\bva\b", np):
            sub_clean = sub.strip()
            if sub_clean:
                tokens.append(sub_clean)
    return tokens


async def _fallback_external_recipe(dish: str) -> str | None:
    d_clean = (dish or "").strip()
    if not d_clean:
        return None
    cache_key = f"recipe_ext:{_norm_vi(d_clean)}"
    cached = _get_cached(cache_key, ttl_sec=1800)
    if cached:
        return cached

    async with httpx.AsyncClient(timeout=5.0, follow_redirects=True) as client:
        # 1. Vietnamese Wikipedia dish summary
        try:
            rw = await client.get(
                "https://vi.wikipedia.org/w/api.php",
                params={"action": "query", "list": "search", "srsearch": f"{d_clean} món ăn", "format": "json", "srlimit": 2},
                headers=WIKI_HEADERS,
            )
            hits = ((rw.json() or {}).get("query") or {}).get("search") or []
            if hits:
                title = hits[0].get("title", "")
                enc = urllib.parse.quote(title.replace(" ", "_"), safe="")
                rs = await client.get(f"https://vi.wikipedia.org/api/rest_v1/page/summary/{enc}", headers=WIKI_HEADERS)
                if rs.status_code == 200 and (rs.json() or {}).get("extract"):
                    ext = re.sub(r"\[\d+\]", "", rs.json()["extract"]).strip()
                    res = (
                        f"Thông tin món '{title}' (từ Wikipedia Tiếng Việt):\n{ext[:550]}\n\n"
                        "Gợi ý: Nếu bạn có sẵn nguyên liệu trong tủ lạnh (ví dụ: 'thịt, trứng, cà chua'), hãy đọc cho mình để mình gợi ý công thức từng bước chi tiết nhé!"
                    )
                    return _set_cached(cache_key, res)
        except Exception:
            pass

        # 2. TheMealDB (international dishes)
        try:
            rm = await client.get("https://www.themealdb.com/api/json/v1/1/search.php", params={"s": d_clean}, headers=BROWSER_HEADERS)
            if rm.status_code == 200:
                meals = (rm.json() or {}).get("meals") or []
                if meals:
                    m = meals[0]
                    ings = []
                    for idx in range(1, 13):
                        ing_n = (m.get(f"strIngredient{idx}") or "").strip()
                        meas = (m.get(f"strMeasure{idx}") or "").strip()
                        if ing_n:
                            ings.append(f"{ing_n} ({meas})" if meas else ing_n)
                    instr = re.sub(r"\s+", " ", (m.get("strInstructions") or "")).strip()[:500]
                    res = (
                        f"Công thức món '{m.get('strMeal', d_clean)}' ({m.get('strArea', 'Quốc tế')}):\n"
                        f"• Nguyên liệu chính: {', '.join(ings[:10])}\n"
                        f"• Cách làm tóm tắt: {instr}"
                    )
                    return _set_cached(cache_key, res)
        except Exception:
            pass
    return None


def _format_recipe(recipe: dict[str, Any], user_tokens: list[str] | None = None) -> str:
    lines = [
        f"Hướng dẫn nấu món: {recipe['name']} (Chuẩn bị: {recipe['prep_time']} | Nấu: {recipe['cook_time']} | Khẩu phần: {recipe['servings']})",
        f"• Nguyên liệu cần chuẩn bị: {recipe['ingredients_text']}",
    ]
    if user_tokens:
        have = [t for t in user_tokens if any(t in tok or tok in t for tok in recipe["tokens"]) or t in _norm_vi(recipe["ingredients_text"])]
        if have:
            lines.append(f"• Nguyên liệu bạn đã có: {', '.join(have)}")
        missing = [tok for tok in recipe["tokens"][:5] if not any(u in tok or tok in u for u in user_tokens)]
        if missing:
            lines.append(f"• Có thể cần bổ sung thêm nhóm: {', '.join(missing)}")
    lines.append("Các bước thực hiện:")
    lines.extend(f"• {st}" for st in recipe["steps"])
    lines.append(f"• Mẹo đầu bếp: {recipe['tip']}")
    return "\n".join(lines)


async def tool_cooking_instructor(dish: Any = "", ingredients: Any = "") -> str:
    d_raw = (str(dish) if dish is not None else "").strip()
    d_norm = _norm_vi(d_raw)
    if isinstance(ingredients, (list, tuple)):
        i_raw = ", ".join(str(x).strip() for x in ingredients if x is not None).strip()
    else:
        i_raw = (str(ingredients) if ingredients is not None else "").strip()
    user_tokens = _tokenize_ingredients(i_raw) if i_raw else []

    if not d_norm and not user_tokens:
        sample = ", ".join(r["name"] for r in _VN_RECIPES[:8])
        return (
            f"Bạn muốn nấu món gì hoặc đang có nguyên liệu gì trong tủ lạnh? "
            f"Mình có thể hướng dẫn chi tiết các món quen thuộc như: {sample}..."
        )

    # 1. Exact/alias match on dish name
    if d_norm:
        matched_recipe: dict[str, Any] | None = None
        for rec in _VN_RECIPES:
            r_norm = _norm_vi(rec["name"])
            if (
                d_norm == r_norm
                or (len(d_norm) >= 2 and (d_norm in r_norm or r_norm in d_norm))
                or any(a == d_norm or (len(d_norm) >= 2 and (a in d_norm or d_norm in a)) for a in rec["aliases"])
            ):
                matched_recipe = rec
                break
        if matched_recipe is not None:
            return _format_recipe(matched_recipe, user_tokens)

    # 2. Match by available ingredients (either dish empty or unmatched)
    if user_tokens:
        scored: list[tuple[int, dict[str, Any], list[str]]] = []
        for rec in _VN_RECIPES:
            ing_blob = _norm_vi(rec["ingredients_text"])
            hits = [
                u
                for u in user_tokens
                if any(u == t or (len(u) >= 2 and (u in t or t in u)) for t in rec["tokens"])
                or (len(u) >= 2 and u in ing_blob)
            ]
            if hits:
                scored.append((len(hits), rec, hits))
        scored.sort(key=lambda x: x[0], reverse=True)
        if scored:
            top_lines = [f"Gợi ý món ngon từ nguyên liệu bạn đang có ({i_raw}):"]
            for cnt, rec, hits in scored[:3]:
                top_lines.append(f"• {rec['name']} (khớp {cnt} nguyên liệu: {', '.join(hits)}) — Nấu khoảng {rec['cook_time']}")
            best_rec = scored[0][1]
            top_lines.append("\nCông thức chi tiết cho món phù hợp nhất:")
            top_lines.append(_format_recipe(best_rec, user_tokens))
            return "\n".join(top_lines)

    # 3. External Wikipedia / TheMealDB fallback for non-built-in dishes
    if d_raw:
        ext = await _fallback_external_recipe(d_raw)
        if ext:
            return ext

    avail = ", ".join(r["name"] for r in _VN_RECIPES[:7])
    return (
        f"Hiện chưa tìm thấy công thức chi tiết cho '{d_raw or i_raw}'. "
        f"Bạn có thể chọn các món gia đình phổ biến như: {avail}, hoặc liệt kê nguyên liệu đang có để mình gợi ý món phù hợp!"
    )


# ---------------------------------------------------------------------------
# 27. DRIVING THEORY 600 (ÔN THI 600 CÂU LÝ THUYẾT LÁI XE)
# ---------------------------------------------------------------------------
_OPT_LETTERS = ("A", "B", "C", "D")


def _format_driving_question(item: dict[str, Any], include_answer: bool = True) -> str:
    crit_tag = " [CÂU ĐIỂM LIỆT]" if item.get("critical") else ""
    cat_label = DRIVING_CATEGORIES.get(item.get("cat", ""), item.get("cat", ""))
    lines = [f"Câu {item['id']} ({cat_label}){crit_tag}: {item['q']}"]
    for idx, opt in enumerate(item["opts"]):
        letter = _OPT_LETTERS[idx] if idx < len(_OPT_LETTERS) else str(idx + 1)
        lines.append(f"• {letter}. {opt}")
    ans_idx = item["ans"]
    ans_letter = _OPT_LETTERS[ans_idx] if ans_idx < len(_OPT_LETTERS) else str(ans_idx + 1)
    if include_answer:
        lines.append(f"Đáp án đúng: {ans_letter}. {item['opts'][ans_idx]}")
        lines.append(f"Giải thích: {item['exp']}")
    else:
        lines.append(
            f"[Gợi ý gia sư AI — KHÔNG đọc đáp án trước khi người dùng trả lời: Đáp án đúng là {ans_letter}. Giải thích: {item['exp']}]"
        )
    return "\n".join(lines)


async def tool_driving_theory_600(mode: Any = "quiz", query: Any = "", license_class: Any = "B2") -> str:
    cls_raw = (str(license_class) if license_class is not None else "B2").strip() or "B2"
    cls = normalize_driving_class(cls_raw)
    exam = DRIVING_EXAM_STRUCTURES.get(cls, DRIVING_EXAM_STRUCTURES["B2"])
    pool = driving_questions_for_class(cls)

    mode_raw = (str(mode) if mode is not None else "quiz").strip() or "quiz"
    m_norm = _norm_vi(mode_raw)
    q_raw = (str(query) if query is not None else "").strip()
    q_norm = _norm_vi(q_raw)

    # Normalize Vietnamese mode aliases
    if any(k in m_norm for k in ("critical", "diem liet", "liet")):
        mode_key = "critical"
    elif any(k in m_norm for k in ("search", "tim", "tra", "rule", "luat", "hoi")):
        mode_key = "search"
    elif any(k in m_norm for k in ("category", "chuyen de", "cau truc", "de thi", "rule_summary")):
        mode_key = "category"
    else:
        mode_key = "quiz"

    # Match optional category keyword inside query
    cat_filter: str | None = None
    cat_aliases = {
        "rule": ("quy tac", "khai niem", "nhuong duong", "vuot xe", "cao toc", "vong xuyen"),
        "speed": ("toc do", "khoang cach", "cu ly", "km h"),
        "alcohol": ("nong do con", "ruou", "bia", "ma tuy"),
        "transport": ("van tai", "hang hoa", "hanh khach", "gio lai"),
        "ethics": ("dao duc", "van hoa", "tai nan"),
        "technique": ("ky thuat", "xuong doc", "ngap nuoc", "suong mu", "so tu dong"),
        "structure": ("cau tao", "sua chua", "abs", "tui khi", "4 ky", "dong co", "kinh chan gio"),
        "sign": ("bien bao", "bien cam", "nguy hiem", "hieu lenh", "chi dan"),
        "sahinh": ("sa hinh", "nga tu", "giao lo", "xe uu tien"),
    }
    if q_norm:
        for ck, kws in cat_aliases.items():
            if ck == q_norm or any(kw in q_norm for kw in kws):
                cat_filter = ck
                break

    if mode_key == "critical":
        crit_pool = [item for item in pool if item.get("critical")]
        if not crit_pool:
            crit_pool = [item for item in DRIVING_QUESTIONS if item.get("critical")]
        matched_crit = crit_pool
        if q_norm:
            m_id = re.search(r"\b(\d{1,3})\b", q_norm)
            if m_id:
                qid = int(m_id.group(1))
                by_id = [item for item in crit_pool if item["id"] == qid]
                if by_id:
                    matched_crit = by_id
            if matched_crit is crit_pool:
                tokens = [t for t in q_norm.split() if len(t) >= 2]
                scored = [
                    (sum(1 for t in tokens if t in _norm_vi(it["q"] + " " + it["exp"])), it)
                    for it in crit_pool
                ]
                scored = [x for x in scored if x[0] > 0]
                scored.sort(key=lambda x: x[0], reverse=True)
                if scored:
                    matched_crit = [x[1] for x in scored[:2]]
        picked = matched_crit[:2] if q_norm else random.sample(crit_pool, k=min(2, len(crit_pool)))
        total_crit = sum(1 for item in DRIVING_QUESTIONS if item.get("critical"))
        blocks = [
            f"Ôn tập CÂU ĐIỂM LIỆT (Tổng {total_crit} câu chuẩn — Hạng {cls}: sai 1 câu điểm liệt sẽ trượt trực tiếp):",
        ]
        blocks.extend(_format_driving_question(it, include_answer=True) for it in picked)
        return "\n\n".join(blocks)

    if mode_key == "category":
        if not q_norm:
            cat_counts = []
            for ck, clabel in DRIVING_CATEGORIES.items():
                cnt = sum(1 for it in pool if it["cat"] == ck)
                cat_counts.append(f"• {clabel} ({ck}): {cnt} câu")
            crit_cnt = sum(1 for it in pool if it.get("critical"))
            return (
                f"Cấu trúc đề thi sát hạch GPLX {exam['name']}:\n"
                f"• Số câu mỗi đề: {exam['total']} câu | Điểm đạt: từ {exam['pass_score']}/{exam['total']} câu | Thời gian: {exam['minutes']} phút | Ngân hàng chuẩn: {exam['bank_size']} câu.\n"
                f"• Quy định bắt buộc: {exam['note']}\n"
                f"• Kho luyện tập hiện có cho hạng {cls}: {len(pool)} câu trọng tâm (gồm {crit_cnt} câu điểm liệt hợp lệ).\n"
                "Các chuyên đề có thể chọn ôn:\n"
                + "\n".join(cat_counts)
            )

        if any(k in q_norm for k in ("diem liet", "liet")):
            return await tool_driving_theory_600("critical", "", cls)

        sections: list[str] = []
        rule_map = {
            "alcohol": "alcohol",
            "speed": "speed",
            "sign": "signs",
            "sahinh": "sahinh",
        }
        if "khoang cach" in q_norm or "cu ly" in q_norm:
            sections.append(DRIVING_QUICK_RULES["distance"])
        elif "uu tien" in q_norm and cat_filter != "sahinh":
            sections.append(DRIVING_QUICK_RULES["priority"])
        elif cat_filter in rule_map:
            sections.append(DRIVING_QUICK_RULES[rule_map[cat_filter]])

        cat_items = [it for it in pool if it["cat"] == cat_filter] if cat_filter else []
        if not cat_items:
            tokens = [t for t in q_norm.split() if len(t) >= 2]
            cat_items = [it for it in pool if any(t in _norm_vi(it["q"] + " " + it["exp"]) for t in tokens)]
        if cat_items:
            samples = random.sample(cat_items, k=min(2, len(cat_items)))
            sections.append("Câu hỏi minh họa:")
            sections.extend(_format_driving_question(it, include_answer=True) for it in samples)
        if not sections:
            sections.append(f"Chưa tìm thấy chuyên đề '{q_raw}'. Hãy thử: 'sa hình', 'biển báo', 'tốc độ', 'nồng độ cồn', 'điểm liệt', 'kỹ thuật', 'cấu tạo'.")
        return "\n\n".join(sections)

    if mode_key == "search":
        if not q_norm:
            return await tool_driving_theory_600("category", "", cls)

        sections = []
        if any(k in q_norm for k in ("con", "ruou", "bia")):
            sections.append(DRIVING_QUICK_RULES["alcohol"])
        if any(k in q_norm for k in ("toc do", "khu dan cu", "cao toc")):
            sections.append(DRIVING_QUICK_RULES["speed"])
        if any(k in q_norm for k in ("khoang cach", "cu ly")):
            sections.append(DRIVING_QUICK_RULES["distance"])
        if any(k in q_norm for k in ("sa hinh", "thu tu", "vong xuyen")):
            sections.append(DRIVING_QUICK_RULES["sahinh"])
        if any(k in q_norm for k in ("bien bao", "bien cam", "bien phu")):
            sections.append(DRIVING_QUICK_RULES["signs"])

        m_id = re.search(r"\bcau\s*(\d{1,3})\b|\b(\d{1,3})\b", q_norm)
        matched_qs: list[dict[str, Any]] = []
        if m_id and not any(k in q_norm for k in ("km", "tuoi", "gio", "met", "phut", "600")):
            qid = int(m_id.group(1) or m_id.group(2))
            matched_qs = [it for it in DRIVING_QUESTIONS if it["id"] == qid]

        if not matched_qs:
            tokens = [t for t in q_norm.split() if len(t) >= 2]
            scored_qs: list[tuple[int, dict[str, Any]]] = []
            for it in pool:
                blob = _norm_vi(it["q"] + " " + " ".join(it["opts"]) + " " + it["exp"])
                sc = sum(2 if t in _norm_vi(it["q"]) else 1 for t in tokens if t in blob)
                if cat_filter and it["cat"] == cat_filter:
                    sc += 2
                if sc > 0:
                    scored_qs.append((sc, it))
            scored_qs.sort(key=lambda x: x[0], reverse=True)
            matched_qs = [x[1] for x in scored_qs[:3]]

        if matched_qs:
            sections.extend(_format_driving_question(it, include_answer=True) for it in matched_qs)
        if not sections:
            return (
                f"Không tìm thấy câu hỏi phù hợp cho '{q_raw}' trong kho hạng {cls}. "
                "Thử tìm theo chủ đề như: 'nồng độ cồn', 'tốc độ', 'khoảng cách an toàn', 'sa hình', 'biển báo', 'cao tốc'."
            )
        return "\n\n".join(sections)

    # Default mode: "quiz"
    quiz_pool = pool
    if q_norm:
        m_id = re.search(r"\bcau\s*(\d{1,3})\b|\b(\d{1,3})\b", q_norm)
        if m_id and not any(k in q_norm for k in ("km", "tuoi", "gio", "met", "phut", "600")):
            qid = int(m_id.group(1) or m_id.group(2))
            by_id = [it for it in DRIVING_QUESTIONS if it["id"] == qid]
            if by_id:
                quiz_pool = by_id
        if quiz_pool is pool and cat_filter:
            filtered = [it for it in pool if it["cat"] == cat_filter]
            if filtered:
                quiz_pool = filtered
        elif quiz_pool is pool:
            tokens = [t for t in q_norm.split() if len(t) >= 2]
            filtered = [it for it in pool if any(t in _norm_vi(it["q"] + " " + it["exp"]) for t in tokens)]
            if filtered:
                quiz_pool = filtered

    picked_q = random.choice(quiz_pool)
    return (
        f"Trắc nghiệm Lý thuyết Lái xe Hạng {cls} ({exam['total']} câu / đạt {exam['pass_score']} / {exam['minutes']} phút):\n\n"
        + _format_driving_question(picked_q, include_answer=False)
    )


# ---------------------------------------------------------------------------
# 27. VN GAMES & QUIZ (NỐI TỪ TIẾNG VIỆT, ĐỐ VUI DÂN GIAN, ĐỐ TÍNH NHẨM)
# ---------------------------------------------------------------------------
from word_chain_data import VN_WORD_CHAIN_WORDS

# Pre-index word-chain dictionary by exact lowercase first syllable (deduplicated)
_VN_WORD_CHAIN_DICT: tuple[str, ...] = tuple(dict.fromkeys(
    w.strip().lower() for w in VN_WORD_CHAIN_WORDS if len(w.strip().split()) == 2
))
_WC_BY_FIRST: dict[str, list[str]] = {}
for _wc_w in _VN_WORD_CHAIN_DICT:
    _WC_BY_FIRST.setdefault(_wc_w.split()[0], []).append(_wc_w)
_WC_WORD_SET: set[str] = set(_VN_WORD_CHAIN_DICT)

_WHISPER_NOISE_PHRASES: tuple[str, ...] = (
    "cam on cac ban da theo doi",
    "hay dang ky kenh",
    "dang ky kenh de ung ho",
    "hen gap lai cac ban",
    "subcribe",
    "subscribe",
    "thank you for watching",
    "thanks for watching",
)


def _edit_dist_le1(a: str, b: str) -> bool:
    """Return True iff Levenshtein edit distance between a and b is <= 1."""
    if a == b:
        return True
    la, lb = len(a), len(b)
    if abs(la - lb) > 1:
        return False
    if la == lb:
        return sum(1 for x, y in zip(a, b) if x != y) <= 1
    if la > lb:
        a, b = b, a
        la, lb = lb, la
    i = j = diffs = 0
    while i < la and j < lb:
        if a[i] == b[j]:
            i += 1
            j += 1
        else:
            diffs += 1
            if diffs > 1:
                return False
            j += 1
    return True


_VN_RIDDLES: tuple[dict[str, str], ...] = (
    {"q": "Con gì đập thì sống, không đập thì chết?", "hint": "Nó nằm ngay trong lồng ngực mỗi người.", "a": "Con tim (trái tim)"},
    {"q": "Cái gì càng rửa càng bẩn?", "hint": "Mỗi ngày bạn đều dùng nó để rửa tay và rửa mặt.", "a": "Nước"},
    {"q": "Cái gì đi nằm, đứng nằm, nằm lại đứng?", "hint": "Nó là một bộ phận ở dưới cùng cơ thể người.", "a": "Bàn chân"},
    {"q": "Con gì mang được cả miếng gỗ lớn nhưng không mang nổi một viên sỏi nhỏ?", "hint": "Nó không phải động vật mà là một dòng nước chảy.", "a": "Con sông"},
    {"q": "Cái gì có cổ mà không có miệng?", "hint": "Bạn mặc nó hàng ngày.", "a": "Cái áo"},
    {"q": "Cái gì có mắt mà không nhìn thấy gì?", "hint": "Nó là một loại quả nhiệt đới rất thơm và ngọt.", "a": "Quả dứa (trái thơm) hoặc quả na"},
    {"q": "Cái gì càng kéo càng ngắn?", "hint": "Người hút thuốc hay cầm trên tay.", "a": "Điếu thuốc lá"},
    {"q": "Con gì có hai cánh nhưng không biết bay, có hai chân nhưng chỉ đứng yên một chỗ?", "hint": "Nó ở ngay lối ra vào nhà bạn.", "a": "Cánh cửa"},
    {"q": "Thân em xưa ở bụi tre, mùa đông xếp lại mùa hè mở ra. Là cái gì?", "hint": "Dùng để tạo gió mát bằng tay.", "a": "Cái quạt giấy (quạt nan)"},
    {"q": "Mình tròn lông mọc xung quanh, khi thì xanh biếc khi thành đỏ au. Quả gì?", "hint": "Quả đặc sản mùa hè, có nhiều râu mềm bên ngoài.", "a": "Quả chôm chôm"},
    {"q": "Quả gì năm múi cắt ngang thành hình ngôi sao năm cánh?", "hint": "Gắn liền với truyện cổ tích Ăn khế trả vàng.", "a": "Quả khế"},
    {"q": "Cái gì có răng mà không bao giờ cắn, ngày nào cũng giúp mình chải đầu?", "hint": "Dùng để làm mượt tóc.", "a": "Cái lược"},
    {"q": "Không sơn mà đỏ, không gõ mà kêu, không khều mà rụng. Là ba thứ gì?", "hint": "Gồm mặt trời, sấm và lá cây hoặc mưa.", "a": "Mặt trời, tiếng sấm và giọt mưa (hoặc lá rụng)"},
    {"q": "Cái gì của bạn nhưng người khác lại dùng nhiều hơn bạn?", "hint": "Ai gặp bạn cũng gọi nó.", "a": "Tên của bạn"},
    {"q": "Bốn chân nhưng chẳng biết đi, quanh năm đứng đó giữ gìn thức ăn. Là cái gì?", "hint": "Đặt ở giữa phòng ăn.", "a": "Cái bàn"},
    {"q": "Có đầu mà chẳng có đuôi, có một khúc giữa nuôi người trần gian. Là cây gì?", "hint": "Cây này ép ra nước rất ngọt.", "a": "Cây mía"},
    {"q": "Cái gì càng cho đi nhiều thì lại càng lớn lên?", "hint": "Khi đào đất, bạn càng xúc đất ra thì nó càng to.", "a": "Cái hố"},
    {"q": "Con gì nhảy nhót trên cành, rất thích ăn chuối lại hay bắt chước người?", "hint": "Động vật thông minh sống trong rừng.", "a": "Con khỉ"},
    {"q": "Vừa bằng hạt đỗ, ăn giỗ cả làng. Là con gì?", "hint": "Con vật bay vo ve quanh mâm cơm.", "a": "Con ruồi"},
    {"q": "Con gì không chân mà leo núi rất giỏi?", "hint": "Nó trườn trên mặt đất.", "a": "Con rắn"},
    {"q": "Cái gì luôn đi tới phía trước mà không bao giờ quay trở lại?", "hint": "Đồng hồ dùng để đo nó.", "a": "Thời gian"},
    {"q": "Cây gì không lá không hoa, sáng ra mở mắt tối về ngủ say?", "hint": "Bật công tắc là sáng cả đường phố.", "a": "Cột đèn đường (cây đèn)"},
    {"q": "Một đàn cò trắng phau phau, ăn no tắm mát rủ nhau đi nằm. Là cái gì?", "hint": "Rửa xong xếp lên giá trong bếp.", "a": "Chồng bát đĩa"},
    {"q": "Da cóc mà bọc bột lọc, bột lọc mà bọc hòn than. Là quả gì?", "hint": "Quả ngọt mùa hè, vỏ nâu sần, cùi trắng trong, hạt đen.", "a": "Quả nhãn (hoặc quả vải)"},
    {"q": "Tháng nào trong năm có 28 ngày?", "hint": "Đừng chỉ nghĩ đến tháng Hai nhé!", "a": "Tất cả 12 tháng trong năm đều có ít nhất 28 ngày"},
    {"q": "Cái gì bạn có thể nắm trong tay phải nhưng không bao giờ nắm được bằng tay trái?", "hint": "Nó là một bộ phận ngay trên tay trái của bạn.", "a": "Khuỷu tay trái (hoặc bàn tay trái)"},
    {"q": "Cái gì biết nói mọi thứ tiếng trên thế giới mà không cần học?", "hint": "Bạn hét vào hang động sẽ nghe thấy nó.", "a": "Tiếng vang"},
    {"q": "Con gì đầu dê mình ốc?", "hint": "Chơi chữ đọc ngược lại tên con vật sống ở sông nước.", "a": "Con dốc (đầu 'dê', mình 'ốc')"},
)


_WORD_CHAIN_SESSIONS: dict[str, dict[str, Any]] = {}


def _get_wc_session(session_id: str) -> dict[str, Any]:
    now = time.time()
    # Prune stale sessions (>30 min) to keep memory tiny
    if len(_WORD_CHAIN_SESSIONS) > 64:
        stale = [k for k, v in _WORD_CHAIN_SESSIONS.items() if now - v.get("updated_at", 0.0) > 1800]
        for k in stale:
            _WORD_CHAIN_SESSIONS.pop(k, None)
    sid = (session_id or "default").strip() or "default"
    st = _WORD_CHAIN_SESSIONS.get(sid)
    if not st:
        st = {"used": set(), "last_word": "", "turns": 0, "updated_at": 0.0}
        _WORD_CHAIN_SESSIONS[sid] = st
    return st


def _wc_has_next(word: str, used: set[str]) -> bool:
    last_syl = word.split()[-1].lower()
    for w in _WC_BY_FIRST.get(last_syl, ()):
        if w not in used:
            return True
    return False


def _pick_wc_starter(used: set[str] | None = None) -> str:
    blocked = used or set()
    # Prefer rich starter words whose last syllable has >= 3 continuations
    rich = [
        w for w in _VN_WORD_CHAIN_DICT
        if w not in blocked and len(_WC_BY_FIRST.get(w.split()[-1], ())) >= 3
    ]
    return random.choice(rich or list(_VN_WORD_CHAIN_DICT))


async def tool_vn_games_quiz(
    mode: Any = "riddle",
    user_input: Any = "",
    difficulty: Any = "medium",
    session_id: str = "default",
) -> str:
    m_raw = _norm_vi(str(mode) if mode is not None else "riddle")
    u_raw = (str(user_input) if user_input is not None else "").strip()
    d_raw = _norm_vi(str(difficulty) if difficulty is not None else "medium")

    if any(k in m_raw for k in ("noi tu", "nui to", "nui tu", "word", "chain", "tu vung")):
        mode_key = "word_chain"
    elif any(k in m_raw for k in ("toan", "math", "nham", "tinh")):
        mode_key = "math"
    else:
        mode_key = "riddle"

    if mode_key == "word_chain":
        now = time.time()
        st = _get_wc_session(session_id)
        u_norm = _norm_vi(u_raw)

        # 1. Filter Whisper silence/ambient hallucinations without breaking the active game
        if u_norm and any(p in u_norm for p in _WHISPER_NOISE_PHRASES):
            if st["last_word"]:
                req_syl = st["last_word"].split()[-1]
                return (
                    f"Mic vừa bắt nhầm tiếng ồn rồi! Ván nối từ vẫn tiếp tục nhé: "
                    f"từ hiện tại là '{st['last_word']}', mời bạn nối từ 2 tiếng bắt đầu bằng '{req_syl}'!"
                )
            return "Mic vừa bắt nhầm tiếng ồn, bạn nói lại từ muốn nối nhé!"

        # 2. Start / Reset new game
        if not u_raw or u_norm in ("bat dau", "start", "van moi", "choi lai", "reset", "new", "choi noi tu", "noi tu"):
            starter = _pick_wc_starter()
            st["used"] = {starter}
            st["last_word"] = starter
            st["turns"] = 0
            st["updated_at"] = now
            last_syl = starter.split()[-1]
            return (
                f"Bắt đầu ván mới Nối Từ Tiếng Việt nhé! Từ mở màn của mình là: '{starter}'. "
                f"Tới lượt bạn nối một từ ghép 2 tiếng bắt đầu bằng tiếng '{last_syl}'!"
            )

        # Auto-reset if session was idle > 15 minutes
        if now - st["updated_at"] > 900:
            st["used"] = set()
            st["last_word"] = ""
            st["turns"] = 0

        # 3. Skip / Change word without losing the game
        if u_norm in ("doi tu", "bo qua", "skip", "tu khac", "doi tu khac"):
            starter = _pick_wc_starter(st["used"])
            st["used"].add(starter)
            st["last_word"] = starter
            st["updated_at"] = now
            last_syl = starter.split()[-1]
            return (
                f"Đổi sang từ mới nhé: '{starter}'. "
                f"Mời bạn nối một từ ghép 2 tiếng bắt đầu bằng tiếng '{last_syl}'!"
            )

        # 4. Hint when player is stuck
        if u_norm in ("goi y", "hint", "bi qua", "chiu", "giup"):
            last_w = st["last_word"]
            if last_w:
                req_syl = last_w.split()[-1].lower()
                hints = [w for w in _WC_BY_FIRST.get(req_syl, ()) if w not in st["used"]]
                if hints:
                    sample = random.choice(hints)
                    return (
                        f"Gợi ý cho bạn nối tiếp từ '{last_w}' (bắt đầu bằng '{req_syl}'): "
                        f"bạn có thể nói '{sample}' nhé!"
                    )
            return "Hiện chưa có từ gợi ý nào, bạn nói 'đổi từ' hoặc 'chơi lại' để mở từ mới nhé!"

        cleaned = re.sub(r"[^\w\sÀ-ỹà-ỹ]", " ", u_raw).strip()
        words = [w.lower() for w in cleaned.split() if w]
        prev_word = st["last_word"]

        # 5. Handle STT dropping the first syllable (e.g. user said "sổ tay", STT heard "tay")
        if len(words) == 1 and prev_word:
            expected_syl = prev_word.split()[-1].lower()
            candidate = f"{expected_syl} {words[0]}"
            if candidate in _WC_WORD_SET or len(words[0]) >= 2:
                words = [expected_syl, words[0]]
        if len(words) < 2:
            return f"Từ '{u_raw}' mới có 1 tiếng thôi. Luật nối từ cần một từ ghép 2 tiếng nhé!"

        user_first, user_second = words[-2], words[-1]
        user_phrase = f"{user_first} {user_second}"
        stt_corrected = False

        # 6. Validate against previous word (with Fuzzy STT auto-correction ONLY for user input)
        if prev_word:
            expected_syl = prev_word.split()[-1].lower()
            expected_norm = _norm_vi(expected_syl)
            first_norm = _norm_vi(user_first)
            if user_first != expected_syl:
                # Accept if STT misheard tone mark OR 1-letter phonetic glitch (e.g., "hẹn phố" -> "hè phố")
                fuzzy_phrase = f"{expected_syl} {user_second}"
                if first_norm == expected_norm or (
                    _edit_dist_le1(first_norm, expected_norm)
                    and (fuzzy_phrase in _WC_WORD_SET or len(expected_norm) >= 2)
                ):
                    user_first = expected_syl
                    user_phrase = fuzzy_phrase
                    stt_corrected = True
                else:
                    return (
                        f"Chưa khớp tiếng cuối rồi! Từ trước là '{prev_word}' kết thúc bằng tiếng '{expected_syl}', "
                        f"bạn cần nối từ 2 tiếng bắt đầu bằng '{expected_syl}' nhé (hoặc nói 'gợi ý' / 'đổi từ')!"
                    )

            if user_phrase in st["used"]:
                return (
                    f"Từ '{user_phrase}' đã dùng trong ván này rồi! "
                    f"Hãy chọn từ 2 tiếng khác bắt đầu bằng tiếng '{expected_syl}' nhé!"
                )

        st["used"].add(user_phrase)
        st["turns"] += 1
        st["updated_at"] = now

        # 7. STRICT EXACT-TONE BOT REPLY ONLY (NEVER strip tones! "hóa" != "hoa", "trái" != "trại")
        last_syl_exact = user_second.lower()
        exact_hits = [w for w in _WC_BY_FIRST.get(last_syl_exact, ()) if w not in st["used"]]

        if exact_hits:
            continuable = [w for w in exact_hits if _wc_has_next(w, st["used"] | {w})]
            reply_word = random.choice(continuable or exact_hits)
            st["used"].add(reply_word)
            st["last_word"] = reply_word
            next_syl = reply_word.split()[-1]
            prefix = f"Chuẩn luôn (lượt {st['turns']})!" if not stt_corrected else f"Chuẩn luôn '{user_phrase}' (lượt {st['turns']})!"
            return (
                f"{prefix} Mình nối tiếp bằng từ: '{reply_word}'. "
                f"Mời bạn nối từ 2 tiếng bắt đầu bằng tiếng '{next_syl}'!"
            )

        total_turns = st["turns"]
        new_starter = _pick_wc_starter()
        st["used"] = {new_starter}
        st["last_word"] = new_starter
        st["turns"] = 0
        return (
            f"Oa, từ '{user_phrase}' khó quá, trong kho của mình hết từ bắt đầu bằng '{last_syl_exact}' rồi! "
            f"Bạn đã thắng ván này sau {total_turns} lượt! "
            f"Chơi ván mới nhé: từ mở màn là '{new_starter}' (nối bằng tiếng '{new_starter.split()[-1]}')."
        )

    if mode_key == "math":
        if any(k in d_raw for k in ("de", "easy", "nho", "be", "mam non")):
            a = random.randint(2, 15)
            b = random.randint(1, 10)
            op = random.choice(("+", "-"))
            if op == "-" and b > a:
                a, b = b, a
            ans = a + b if op == "+" else a - b
            op_vi = "cộng" if op == "+" else "trừ"
            return f"Đố tính nhẩm dễ: {a} {op_vi} {b} bằng mấy? [Đáp án chuẩn cho AI: {ans}]"
        if any(k in d_raw for k in ("kho", "hard", "nang cao", "thu thach")):
            a = random.randint(4, 12)
            b = random.randint(3, 9)
            c = random.randint(5, 25)
            op2 = random.choice(("+", "-"))
            ans = a * b + c if op2 == "+" else a * b - c
            op2_vi = "cộng" if op2 == "+" else "trừ"
            return f"Đố tính nhẩm khó: {a} nhân {b}, sau đó {op2_vi} {c} bằng mấy? [Đáp án chuẩn cho AI: {ans}]"
        # medium
        kind = random.choice(("mul", "add", "sub"))
        if kind == "mul":
            a, b = random.randint(3, 9), random.randint(3, 9)
            return f"Đố tính nhẩm: {a} nhân {b} bằng mấy? [Đáp án chuẩn cho AI: {a * b}]"
        a, b = random.randint(15, 65), random.randint(12, 45)
        if kind == "sub":
            if b > a:
                a, b = b, a
            return f"Đố tính nhẩm: {a} trừ {b} bằng mấy? [Đáp án chuẩn cho AI: {a - b}]"
        return f"Đố tính nhẩm: {a} cộng {b} bằng mấy? [Đáp án chuẩn cho AI: {a + b}]"

    # Default: riddle
    item = random.choice(_VN_RIDDLES)
    return (
        f"Câu đố vui: {item['q']}\n"
        f"[Gợi ý nếu người dùng bí: {item['hint']} | Đáp án chuẩn cho AI: {item['a']}]"
    )


def _clean_yt_song_title(raw_title: str) -> str:
    """Làm sạch tiêu đề video YouTube để giữ lại Tên bài hát & Ca sĩ gọn gàng."""
    t = re.sub(r"\[[^\]]*\]|\([^)]*(?:lyric|kara|official|mv|audio|remix|cover|video|hd|4k|vietsub|tone)[^)]*\)", "", raw_title, flags=re.IGNORECASE)
    t = re.sub(r"\|\s*(?:Official|Lyric|Video|Audio|MV|Music).*$", "", t, flags=re.IGNORECASE)
    t = re.sub(r"\s{2,}", " ", t).strip(" -–|•🎵✨")
    return t


async def _fetch_yt_suggest(client: httpx.AsyncClient, query: str) -> list[str]:
    try:
        r = await client.get(
            "https://suggestqueries.google.com/complete/search",
            params={"client": "firefox", "ds": "yt", "q": query},
        )
        if r.status_code == 200:
            data = r.json()
            if isinstance(data, list) and len(data) > 1 and isinstance(data[1], list):
                return [str(x).strip() for x in data[1][:4] if str(x).strip()]
    except Exception:
        pass
    return []


async def _fetch_yt_song_titles(client: httpx.AsyncClient, query: str) -> list[str]:
    try:
        r = await client.get(
            "https://www.youtube.com/results",
            params={"search_query": f"{query} lyrics"},
            headers={
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
                "Accept-Language": "vi-VN,vi;q=0.9,en;q=0.8",
            },
        )
        if r.status_code == 200:
            raw_titles = re.findall(r'"title":\{"runs":\[\{"text":"([^"]+)"\}\]', r.text)
            seen: set[str] = set()
            cleaned: list[str] = []
            for raw in raw_titles[:12]:
                clean = _clean_yt_song_title(raw)
                key = _norm_vi(clean)
                if clean and len(clean) >= 4 and key not in seen:
                    seen.add(key)
                    cleaned.append(clean)
                if len(cleaned) >= 5:
                    break
            return cleaned
    except Exception:
        pass
    return []


async def _fetch_lrclib_candidates(client: httpx.AsyncClient, query: str) -> list[str]:
    try:
        r = await client.get("https://lrclib.net/api/search", params={"q": query})
        if r.status_code == 200:
            items = r.json()
            if isinstance(items, list):
                out: list[str] = []
                seen: set[str] = set()
                for it in items[:6]:
                    track = str(it.get("trackName") or "").strip()
                    artist = str(it.get("artistName") or "").strip()
                    label = f"{track} - {artist}" if artist else track
                    key = _norm_vi(label)
                    if track and key not in seen:
                        seen.add(key)
                        out.append(label)
                    if len(out) >= 3:
                        break
                return out
    except Exception:
        pass
    return []


async def tool_find_song_by_lyrics(lyrics: str = "") -> str:
    """Đoán tên bài hát và ca sĩ từ một câu hát hoặc vài từ trong lời bài hát."""
    q = str(lyrics or "").strip().strip('"\'“”')
    if not q or len(q) < 2:
        return "Bạn hãy đọc hoặc hát lại một câu rõ hơn (ít nhất 2–3 từ trong bài hát) để mình đoán tên bài nhé."

    cache_key = f"lyrics_find:{_norm_vi(q)}"
    cached = _get_cached(cache_key, ttl_sec=600)
    if cached:
        return cached

    async with httpx.AsyncClient(timeout=10.0, follow_redirects=True) as client:
        suggests, yt_titles, lrc_items = await asyncio.gather(
            _fetch_yt_suggest(client, q),
            _fetch_yt_song_titles(client, q),
            _fetch_lrclib_candidates(client, q),
        )

    # Nếu chưa ra kết quả từ câu gốc, thử lại với câu gợi ý đầy đủ từ YouTube Suggest
    if not yt_titles and suggests:
        async with httpx.AsyncClient(timeout=10.0, follow_redirects=True) as client:
            yt_titles = await _fetch_yt_song_titles(client, suggests[0])

    candidates: list[str] = []
    seen: set[str] = set()
    for item in yt_titles + lrc_items:
        key = _norm_vi(item)
        if key and key not in seen:
            seen.add(key)
            candidates.append(item)
        if len(candidates) >= 3:
            break

    if not candidates:
        return (
            f"Mình chưa tìm thấy bài hát nào khớp rõ với câu \"{q}\". "
            "Bạn thử đọc thêm 1 câu điệp khúc hoặc vài từ đặc trưng hơn giúp mình nhé."
        )

    lines = [f"Kết quả tra cứu theo câu hát \"{q}\":"]
    if suggests:
        lines.append(f"- Câu đầy đủ gợi ý: {suggests[0]}")
    for idx, c in enumerate(candidates, 1):
        lines.append(f"{idx}. {c}")
    lines.append(
        "[Hướng dẫn AI: Hãy nói ngắn gọn tên bài hát & ca sĩ khớp nhất ở mục 1 (có thể nêu thêm mục 2 nếu chưa chắc), "
        "KHÔNG tự động gọi self.music.play_song để phát nhạc, chỉ hỏi lại xem người dùng có muốn mở bài này không.]"
    )
    return _set_cached(cache_key, "\n".join(lines))


# ---------------------------------------------------------------------------
# MCP SCHEMA & DISPATCHER (28 TOOLS)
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
            "description": "Xem thời tiết hiện tại và dự báo 3 ngày (nhiệt độ, độ ẩm, khả năng mưa) tại 63 tỉnh thành Việt Nam hoặc thế giới.",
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
        {
            "name": "google_wiki_search",
            "description": "Tìm kiếm tổng hợp đa nguồn miễn phí từ Wikipedia Tiếng Việt, Wikipedia Tiếng Anh, DuckDuckGo và tin tức RSS (Google News / Bing News) cho mọi câu hỏi kiến thức, công nghệ, lịch sử, đời sống.",
            "inputSchema": {
                "type": "object",
                "properties": {"query": {"type": "string", "description": "Từ khóa hoặc câu hỏi cần tìm kiếm."}},
                "required": ["query"],
            },
        },
        {
            "name": "english_speaking_practice",
            "description": "Gia sư luyện nói Tiếng Anh giao tiếp cho người Việt: tạo hội thoại theo chủ đề và trình độ, từ vựng kèm phiên âm IPA, mẹo phát âm âm cuối và sửa lỗi ngữ pháp câu người dùng vừa nói.",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "topic": {"type": "string", "description": "Chủ đề luyện nói (VD: 'greeting', 'restaurant', 'travel', 'shopping', 'job interview', 'hotel', 'doctor', 'family', 'daily') hoặc một từ tiếng Anh cần tra IPA."},
                    "level": {"type": "string", "description": "Trình độ: 'beginner' (mặc định), 'intermediate', hoặc 'advanced'."},
                    "user_sentence": {"type": "string", "description": "Câu tiếng Anh người dùng vừa nói để gia sư kiểm tra ngữ pháp, lỗi hay mắc và gợi ý cách nói tự nhiên hơn."},
                },
                "required": ["topic"],
            },
        },
        {
            "name": "kids_storytelling",
            "description": "Kể chuyện cổ tích Việt Nam, truyền thuyết và truyện ngụ ngôn cho bé theo độ tuổi (Tấm Cám, Thánh Gióng, Cây tre trăm đốt, Mai An Tiêm, Rùa và Thỏ, Cóc kiện trời, Sơn Tinh Thủy Tinh, Bánh chưng bánh dày, Chú Cuội, Ăn khế trả vàng...) kèm bài học và câu hỏi tương tác.",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "topic": {"type": "string", "description": "Tên truyện hoặc chủ đề (VD: 'Tấm Cám', 'Thánh Gióng', 'Rùa và Thỏ', 'ngủ ngon', hoặc để trống để kể ngẫu nhiên)."},
                    "age_group": {"type": "string", "description": "Nhóm tuổi: '2-4' (ngắn dịu dàng), '4-8' (sinh động, mặc định), '8-12' (đầy đủ chi tiết)."},
                },
            },
        },
        {
            "name": "cooking_instructor",
            "description": "Đầu bếp gia đình hướng dẫn nấu ăn các món Việt truyền thống từng bước chi tiết (Phở bò, Bún chả, Thịt kho tàu, Canh chua, Cá kho tộ, Trứng chiên, Rau muống xào tỏi, Cơm tấm...) và gợi ý món từ nguyên liệu đang có.",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "dish": {"type": "string", "description": "Tên món ăn cần hướng dẫn (VD: 'Phở bò', 'Thịt kho tàu', 'Canh chua', hoặc để trống nếu chỉ nhập nguyên liệu)."},
                    "ingredients": {"type": "string", "description": "Các nguyên liệu đang có sẵn, cách nhau bởi dấu phẩy (VD: 'trứng, cà chua, hành lá')."},
                },
            },
        },
        {
            "name": "driving_theory_600",
            "description": "Ôn thi 600 câu hỏi lý thuyết sát hạch giấy phép lái xe Việt Nam (hạng A1, A2, A, B1, B2, B, C1, C, D, E): thi thử trắc nghiệm, luyện đủ 60 câu điểm liệt, tra cứu quy tắc tốc độ/nồng độ cồn/biển báo/sa hình.",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "mode": {"type": "string", "description": "Chế độ: 'quiz' (hỏi trắc nghiệm, mặc định), 'critical' (ôn câu điểm liệt), 'search' (tìm câu hỏi/quy tắc), hoặc 'category' (xem cấu trúc đề & chuyên đề)."},
                    "query": {"type": "string", "description": "Từ khóa, số câu hoặc chuyên đề (VD: 'sa hình', 'biển báo', 'tốc độ', 'nồng độ cồn', 'câu 32')."},
                    "license_class": {"type": "string", "description": "Hạng bằng lái: 'A1', 'A2', 'A', 'B1', 'B2' (mặc định), 'B', 'C1', 'C', 'D', 'E'."},
                },
            },
        },
        {
            "name": "vn_games_quiz",
            "description": "BẮT BUỘC gọi công cụ này mỗi khi người dùng muốn chơi Nối từ tiếng Việt (word_chain, kể cả khi mic nghe nhầm 'núi tờ'/'núi tử'/'nói từ') hoặc đang nói bất kỳ từ nào trong ván nối từ — kể cả khi mic nghe hơi lệch 1 chữ/dấu (VD cần 'hè' mà mic ghi 'hẹn phố') vẫn PHẢI gọi công cụ với user_input đó để công cụ tự sửa lỗi mic và nối chuẩn dấu thanh; cũng dùng để chơi Đố vui dân gian (riddle) hoặc Đố nhanh tính nhẩm (math).",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "mode": {"type": "string", "description": "Chế độ chơi: 'word_chain' (nối từ tiếng Việt), 'riddle' (đố vui dân gian/đố mẹo, mặc định), hoặc 'math' (đố nhanh tính nhẩm)."},
                    "user_input": {"type": "string", "description": "Từ người dùng vừa nói (khi đang nối từ), 'gợi ý' khi bí, 'đổi từ' khi muốn qua từ khác, hoặc để trống/'bắt đầu' để mở ván mới."},
                    "difficulty": {"type": "string", "description": "Độ khó cho tính nhẩm: 'easy' (dễ, cho bé), 'medium' (trung bình, mặc định), hoặc 'hard' (khó)."},
                },
            },
        },
        {
            "name": "find_song_by_lyrics",
            "description": "Tra cứu và đoán tên bài hát, ca sĩ khi người dùng hát hoặc đọc một câu, vài từ lời bài hát (nhạc Việt hoặc nhạc ngoại). Chỉ dùng để trả lời tên bài hát và hỏi lại người dùng, KHÔNG tự ý phát nhạc nếu người dùng chưa yêu cầu mở.",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "lyrics": {"type": "string", "description": "Câu hát hoặc vài từ trong lời bài hát mà người dùng vừa đọc/hát."},
                },
                "required": ["lyrics"],
            },
        },
        {
            "name": "pc_control",
            "description": (
                "ƯU TIÊN SỐ 1 để điều khiển máy tính Windows như một AI Agent tự hành thực thụ qua Cloud Relay. "
                "QUAN TRỌNG: Với mọi tác vụ từ 2 bước trở lên (tìm thư mục/file, đọc tài liệu .md/.docx/.pdf, tóm tắt & tạo file Word chuyên nghiệp, "
                "vào Shopee tìm sản phẩm + lọc giá rẻ nhất/hỏa tốc, lấy file ảnh/video đăng bài Facebook/TikTok), "
                "BẮT BUỘC gom toàn bộ yêu cầu của người dùng vào ĐÚNG 1 LỆNH `action='agent'` để PC Agent tự làm trọn vẹn từ đầu tới cuối "
                "(KHÔNG tự chia nhỏ gọi `read_screen`/`click_text` rời rạc!). "
                "Cũng hỗ trợ mở/đóng app, nhắn tin Zalo, hỏi tiến độ/xác nhận/hủy tác vụ, và tắt/ngủ/khóa máy tính."
            ),
            "inputSchema": {
                "type": "object",
                "properties": {
                    "action": {
                        "type": "string",
                        "description": (
                            "Hành động: 'agent' (ưu tiên cho mọi tác vụ tự nhiên/nhiều bước: Shopee lọc giá+hỏa tốc, lấy file đăng bài, đọc màn hình...), "
                            "'agent_status' (hỏi tiến độ/kết quả tác vụ đang chạy), "
                            "'agent_confirm' (xác nhận bấm đăng bài/đặt hàng hoặc tiếp tục sau khi người dùng kéo CAPTCHA/đăng nhập), "
                            "'agent_cancel' (dừng/hủy tác vụ đang chạy), 'find_files' (tìm file trong máy), "
                            "'open_app', 'close_app', 'zalo_send', 'read_screen', 'click_text', 'type_text', 'shutdown', 'sleep', 'lock', 'restart', 'cancel'."
                        ),
                    },
                    "target": {
                        "type": "string",
                        "description": "Tên ứng dụng/web (zalo, youtube, shopee, messenger, facebook, chrome, solidworks...), người nhận Zalo, hoặc tên nút cần bấm.",
                    },
                    "content": {
                        "type": "string",
                        "description": "Nguyên câu yêu cầu (khi action='agent'), từ khóa tìm kiếm, hoặc nội dung tin nhắn/chữ cần gõ.",
                    },
                    "auto_send": {
                        "type": "boolean",
                        "description": "Tự nhấn Enter gửi đi (mặc định true).",
                    },
                },
                "required": ["action"],
            },
        },
        {
            "name": "smart_home",
            "description": (
                "Điều khiển các thiết bị nhà thông minh Tuya / Smart Life trong nhà người dùng "
                "(đèn phòng ngủ, đèn phòng khách, công tắc Wi-Fi, T34-MINI, ổ cắm, quạt, điều hòa, kịch bản Smart). "
                "LUÔN gọi công cụ này khi người dùng bảo bật/tắt đèn trong phòng/nhà, bật/tắt công tắc/ổ cắm/quạt/thiết bị thông minh, "
                "tắt hết đèn, kiểm tra thiết bị đang bật hay tắt, chỉnh độ sáng/nhiệt độ, hoặc chạy kịch bản Smart Life. "
                "(Lưu ý: chỉ gọi self.lamp.* cho đèn LED nhỏ gắn trên thân robot; đèn/thiết bị trong nhà LUÔN gọi smart_home)."
            ),
            "inputSchema": {
                "type": "object",
                "properties": {
                    "action": {
                        "type": "string",
                        "description": (
                            "Hành động: 'turn_on' (bật), 'turn_off' (tắt), 'toggle' (đảo trạng thái), "
                            "'list' (liệt kê tất cả thiết bị & kịch bản trong nhà), 'status' (kiểm tra đang bật hay tắt), "
                            "'set_brightness' (chỉnh độ sáng đèn 1-100%), 'set_temp' (chỉnh nhiệt độ °C), 'run_scene' (chạy kịch bản Smart)."
                        ),
                    },
                    "device": {
                        "type": "string",
                        "description": "Tên thiết bị hoặc kịch bản (VD: 'đèn phòng ngủ', 'T34', 'công tắc phòng khách', 'tất cả đèn', 'tất cả').",
                    },
                    "value": {
                        "type": "number",
                        "description": "Giá trị số (tùy chọn): % độ sáng (1-100) khi set_brightness, hoặc nhiệt độ °C khi set_temp.",
                    },
                },
                "required": ["action"],
            },
        },
    ]


async def execute_mcp_tool(name: str, arguments: dict[str, Any] | None = None, session_id: str = "default") -> str:
    args = arguments or {}
    # Canonical 28 tools + backward-compatible aliases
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
    if name in ("google_wiki_search", "web_search", "google_search", "wiki_search"):
        return await tool_google_wiki_search(args.get("query", ""))
    if name in ("english_speaking_practice", "english_tutor"):
        return await tool_english_speaking_practice(
            args.get("topic", "daily"),
            args.get("level", "beginner"),
            args.get("user_sentence", ""),
        )
    if name in ("kids_storytelling", "storytelling"):
        return await tool_kids_storytelling(args.get("topic", ""), args.get("age_group", "4-8"))
    if name in ("cooking_instructor", "cooking_recipe"):
        return await tool_cooking_instructor(args.get("dish", ""), args.get("ingredients", ""))
    if name in ("driving_theory_600", "driving_exam"):
        return await tool_driving_theory_600(
            args.get("mode", "quiz"),
            args.get("query", ""),
            args.get("license_class", "B2"),
        )
    if name in ("vn_games_quiz", "games_quiz", "noi_tu", "do_vui", "toan_nham"):
        return await tool_vn_games_quiz(
            args.get("mode", "riddle"),
            args.get("user_input", ""),
            args.get("difficulty", "medium"),
            session_id=session_id,
        )
    if name in ("find_song_by_lyrics", "identify_song_by_lyrics", "tim_bai_hat", "doan_ten_bai_hat"):
        return await tool_find_song_by_lyrics(args.get("lyrics", ""))
    if name in ("pc_control", "pc_remote", "dieu_khien_may_tinh"):
        if _PC_RELAY_HANDLER is None:
            return "Tính năng Cloud PC Relay chưa được kích hoạt trên máy chủ."
        return await _PC_RELAY_HANDLER(args, session_id=session_id)
    if name in ("smart_home", "tuya_control", "nha_thong_minh", "dieu_khien_nha"):
        if _SMART_HOME_HANDLER is None:
            return "Tính năng điều khiển nhà thông minh Tuya / Smart Life chưa được bật trên máy chủ."
        return await _SMART_HOME_HANDLER(args, session_id=session_id)
    raise ValueError(f"Unknown tool: {name}")
