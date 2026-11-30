"""
Bộ 10 Công Cụ MCP Thực Tế Cho Robot AI Xiaozhi Tại Việt Nam:
1. get_gold_price: Giá vàng SJC, vàng nhẫn 9999 SJC, DOJI, PNJ (theo chỉ & theo lượng)
2. get_fuel_price: Giá xăng dầu bán lẻ Petrolimex mới nhất (Vùng 1 & Vùng 2)
3. get_vn_weather: Thời tiết hiện tại & dự báo 3 ngày cho 63 tỉnh thành Việt Nam
4. get_exchange_rate: Tỷ giá ngoại tệ Vietcombank (USD, EUR, JPY, KRW, GBP...) & giá Bitcoin/ETH
5. get_lunar_calendar: Tra cứu Âm lịch Việt Nam, Can Chi, Giờ Hoàng Đạo, đếm ngược Tết Nguyên Đán
6. get_vn_news: Tin tức nóng trong ngày từ VnExpress theo 8 chuyên mục
7. get_lottery_result: Kết quả Xổ số Kiến thiết 3 miền (Miền Bắc, Miền Trung, Miền Nam)
8. read_vietnamese_poem: Tra cứu nguyên văn bài thơ Việt Nam (vi.wikisource.org)
9. search_knowledge_vn: Tra cứu Wikipedia Tiếng Việt & tin tức Google News thời gian thực
10. get_shop_info_and_products: Tư vấn sản phẩm, bảng giá, khuyến mãi & thông tin cửa hàng của chủ Robot
"""

import re
import time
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
    "User-Agent": "XiaoZhiVN-MCPHub/2.0 (https://xiaozhi.me; contact@iot.vn)"
}

# Simple TTL cache to respond in <5ms and avoid hammering upstream websites
_CACHE: dict[str, tuple[float, str]] = {}


def _get_cached(key: str, ttl_sec: int = 300) -> str | None:
    entry = _CACHE.get(key)
    if entry and (time.time() - entry[0]) < ttl_sec:
        return entry[1]
    return None


def _set_cached(key: str, val: str) -> str:
    _CACHE[key] = (time.time(), val)
    return val


WMO_VI = {
    0: "trời quang đãng",
    1: "trời nắng nhẹ",
    2: "có mây rải rác",
    3: "trời nhiều mây",
    45: "có sương mù",
    48: "sương mù dày",
    51: "mưa phùn nhẹ",
    53: "mưa phùn vừa",
    55: "mưa phùn dày",
    61: "mưa nhỏ",
    63: "mưa vừa",
    65: "mưa to",
    80: "mưa rào nhẹ",
    81: "mưa rào vừa",
    82: "mưa rào lớn",
    95: "có dông",
    96: "dông kèm mưa lớn",
}

VN_CITIES = {
    "hà nội": ("Hà Nội", 21.0285, 105.8542),
    "ha noi": ("Hà Nội", 21.0285, 105.8542),
    "hồ chí minh": ("TP. Hồ Chí Minh", 10.8231, 106.6297),
    "sài gòn": ("TP. Hồ Chí Minh", 10.8231, 106.6297),
    "tphcm": ("TP. Hồ Chí Minh", 10.8231, 106.6297),
    "tp hcm": ("TP. Hồ Chí Minh", 10.8231, 106.6297),
    "đà nẵng": ("Đà Nẵng", 16.0544, 108.2022),
    "hải phòng": ("Hải Phòng", 20.8449, 106.6881),
    "cần thơ": ("Cần Thơ", 10.0452, 105.7469),
    "huế": ("Huế", 16.4637, 107.5909),
    "nha trang": ("Nha Trang", 12.2388, 109.1967),
    "đà lạt": ("Đà Lạt", 11.9404, 108.4583),
    "vũng tàu": ("Vũng Tàu", 10.3460, 107.0843),
    "bình dương": ("Bình Dương", 10.9804, 106.6519),
    "đồng nai": ("Đồng Nai", 10.9574, 106.8426),
    "quảng ninh": ("Quảng Ninh", 20.9599, 107.0425),
    "hạ long": ("Hạ Long", 20.9599, 107.0425),
    "thanh hóa": ("Thanh Hóa", 19.8067, 105.7852),
    "nghệ an": ("Nghệ An", 18.6796, 105.6813),
    "vinh": ("TP. Vinh", 18.6796, 105.6813),
    "bắc ninh": ("Bắc Ninh", 21.1861, 106.0763),
    "bắc giang": ("Bắc Giang", 21.2731, 106.1946),
    "hải dương": ("Hải Dương", 20.9373, 106.3146),
    "hưng yên": ("Hưng Yên", 20.6464, 106.0511),
    "thái nguyên": ("Thái Nguyên", 21.5942, 105.8482),
    "nam định": ("Nam Định", 20.4388, 106.1621),
    "thái bình": ("Thái Bình", 20.4463, 106.3366),
    "ninh bình": ("Ninh Bình", 20.2506, 105.9745),
    "vĩnh phúc": ("Vĩnh Phúc", 21.3089, 105.6049),
    "phú thọ": ("Phú Thọ", 21.3227, 105.4020),
    "lào cai": ("Lào Cai", 22.4856, 103.9707),
    "sapa": ("Sa Pa", 22.3364, 103.8438),
    "sa pa": ("Sa Pa", 22.3364, 103.8438),
    "quy nhơn": ("Quy Nhơn", 13.7830, 109.2197),
    "buôn ma thuột": ("Buôn Ma Thuột", 12.6667, 108.0500),
    "đắk lắk": ("Đắk Lắk", 12.6667, 108.0500),
    "phú quốc": ("Phú Quốc", 10.2270, 103.9632),
}


def _chi_to_luong_str(price_chi_str: str) -> str:
    digits = re.sub(r"[^\d]", "", price_chi_str)
    if not digits:
        return price_chi_str
    val_chi = int(digits)
    val_luong = val_chi * 10
    trieu = val_luong / 1_000_000
    return f"{trieu:.2f} triệu đồng/lượng ({val_chi:,}đ/chỉ)".replace(",", ".")


async def tool_get_gold_price(brand: str = "all") -> str:
    cache_key = f"gold:{(brand or 'all').lower()}"
    cached = _get_cached(cache_key, ttl_sec=300)
    if cached:
        return cached

    lines = []
    async with httpx.AsyncClient(timeout=8.0, follow_redirects=True, headers=BROWSER_HEADERS) as client:
        for label, url in [
            ("SJC", "https://webgia.com/gia-vang/sjc/"),
            ("DOJI", "https://webgia.com/gia-vang/doji/"),
            ("PNJ", "https://webgia.com/gia-vang/pnj/"),
        ]:
            if brand and brand.lower() not in ("all", "tất cả", "") and label.lower() not in brand.lower():
                continue
            try:
                r = await client.get(url)
                if r.status_code != 200:
                    continue
                soup = BeautifulSoup(r.text, "html.parser")
                picked = 0
                for tr in soup.select("table tr"):
                    cells = [td.get_text(" ", strip=True) for td in tr.find_all(["td"])]
                    if len(cells) >= 3 and re.search(r"\d+\.\d{3}\.\d{3}", cells[-2]) and re.search(r"\d+\.\d{3}\.\d{3}", cells[-1]):
                        name = " - ".join(cells[:-2])
                        buy = _chi_to_luong_str(cells[-2])
                        sell = _chi_to_luong_str(cells[-1])
                        lines.append(f"• [{label}] {name}: Mua vào {buy} | Bán ra {sell}")
                        picked += 1
                        if picked >= 2:
                            break
            except Exception:
                continue

    if not lines:
        return "Hiện tại chưa lấy được bảng giá vàng trực tuyến, vui lòng thử lại sau ít phút."

    now_str = datetime.now(VN_TZ).strftime("%H:%M ngày %d/%m/%Y")
    result = f"Bảng giá vàng tại Việt Nam cập nhật lúc {now_str}:\n" + "\n".join(lines)
    return _set_cached(cache_key, result)


async def tool_get_fuel_price() -> str:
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
    result = f"Bảng giá bán lẻ xăng dầu Petrolimex hôm nay ({now_str}):\n" + "\n".join(rows[:6])
    return _set_cached("fuel_vn", result)


async def tool_get_vn_weather(location: str = "Hà Nội") -> str:
    loc_clean = (location or "Hà Nội").strip()
    cache_key = f"weather:{loc_clean.lower()}"
    cached = _get_cached(cache_key, ttl_sec=300)
    if cached:
        return cached

    async with httpx.AsyncClient(timeout=8.0) as client:
        city_name, lat, lon = None, None, None
        low = loc_clean.lower()
        for k, v in VN_CITIES.items():
            if k in low:
                city_name, lat, lon = v
                break
        if lat is None:
            try:
                rg = await client.get(
                    "https://geocoding-api.open-meteo.com/v1/search",
                    params={"name": loc_clean, "count": 1, "language": "vi", "format": "json"},
                )
                results = (rg.json() or {}).get("results") or []
                if results:
                    city_name = results[0].get("name", loc_clean)
                    lat, lon = results[0]["latitude"], results[0]["longitude"]
            except Exception:
                pass
        if lat is None:
            city_name, lat, lon = "Hà Nội", 21.0285, 105.8542

        r = await client.get(
            "https://api.open-meteo.com/v1/forecast",
            params={
                "latitude": lat,
                "longitude": lon,
                "current": "temperature_2m,relative_humidity_2m,apparent_temperature,weather_code,wind_speed_10m",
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
        desc = WMO_VI.get(cur.get("weather_code", 1), "trời mát mẻ")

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
            f"độ ẩm {hum}%, gió {wind} km/h.\nDự báo:\n" + "\n".join(forecast_lines)
        )
        return _set_cached(cache_key, res)


async def tool_get_exchange_rate(currency: str = "USD") -> str:
    cur_q = (currency or "USD").strip().upper()
    cache_key = f"fx:{cur_q}"
    cached = _get_cached(cache_key, ttl_sec=600)
    if cached:
        return cached

    lines = []
    async with httpx.AsyncClient(timeout=8.0, headers=BROWSER_HEADERS) as client:
        try:
            r = await client.get("https://portal.vietcombank.com.vn/Usercontrols/TVPortal.TyGia/pXML.aspx")
            if r.status_code == 200:
                root = ET.fromstring(r.text)
                targets = {"USD", "EUR", "JPY", "KRW", "GBP", "AUD", "SGD", "THB", "CNY"}
                if len(cur_q) == 3 and cur_q not in ("ALL", "BTC", "ETH"):
                    targets.add(cur_q)
                for el in root.findall(".//Exrate"):
                    code = el.attrib.get("CurrencyCode", "")
                    if cur_q not in ("ALL", "") and cur_q not in ("BTC", "ETH") and len(cur_q) == 3:
                        if code != cur_q and code != "USD":
                            continue
                    elif code not in targets:
                        continue
                    lines.append(
                        f"• {code} ({el.attrib.get('CurrencyName', '').strip()}): "
                        f"Mua chuyển khoản {el.attrib.get('Transfer', '-')} VNĐ | Bán ra {el.attrib.get('Sell', '-')} VNĐ"
                    )
        except Exception:
            pass

        if cur_q in ("BTC", "ETH", "CRYPTO", "ALL") or "BITCOIN" in cur_q:
            try:
                rc = await client.get(
                    "https://api.coingecko.com/api/v3/simple/price",
                    params={"ids": "bitcoin,ethereum", "vs_currencies": "usd,vnd"},
                )
                cd = rc.json()
                if "bitcoin" in cd:
                    lines.append(f"• Bitcoin (BTC): {cd['bitcoin']['usd']:,} USD (~{cd['bitcoin']['vnd']:,} VNĐ)")
                if "ethereum" in cd:
                    lines.append(f"• Ethereum (ETH): {cd['ethereum']['usd']:,} USD (~{cd['ethereum']['vnd']:,} VNĐ)")
            except Exception:
                pass

    if not lines:
        return "Chưa tra cứu được tỷ giá lúc này, vui lòng thử lại sau."
    return _set_cached(cache_key, "Tỷ giá cập nhật mới nhất (Vietcombank & Quốc tế):\n" + "\n".join(lines))


async def tool_get_lunar_calendar(solar_date: str = "") -> str:
    target = None
    if solar_date and solar_date.strip():
        m = re.search(r"(\d{1,2})[/\-.](\d{1,2})(?:[/\-.](\d{4}))?", solar_date.strip())
        if m:
            dd, mm = int(m.group(1)), int(m.group(2))
            yy = int(m.group(3)) if m.group(3) else datetime.now(VN_TZ).year
            try:
                target = date(yy, mm, dd)
            except ValueError:
                target = None
    return format_lunar_info(target)


VNEXPRESS_FEEDS = {
    "mới nhất": "https://vnexpress.net/rss/tin-moi-nhat.rss",
    "thời sự": "https://vnexpress.net/rss/thoi-su.rss",
    "kinh doanh": "https://vnexpress.net/rss/kinh-doanh.rss",
    "công nghệ": "https://vnexpress.net/rss/so-hoa.rss",
    "thế giới": "https://vnexpress.net/rss/the-gioi.rss",
    "thể thao": "https://vnexpress.net/rss/the-thao.rss",
    "giải trí": "https://vnexpress.net/rss/giai-tri.rss",
    "sức khỏe": "https://vnexpress.net/rss/suc-khoe.rss",
}


async def tool_get_vn_news(topic: str = "mới nhất") -> str:
    t_low = (topic or "mới nhất").strip().lower()
    feed_url = VNEXPRESS_FEEDS["mới nhất"]
    chosen_topic = "Tin mới nhất"
    for k, u in VNEXPRESS_FEEDS.items():
        if k in t_low:
            feed_url = u
            chosen_topic = k.capitalize()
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


LOTTERY_FEEDS = {
    "miền bắc": ("Xổ số Miền Bắc (XSMB)", "https://xskt.com.vn/rss-feed/mien-bac-xsmb.rss"),
    "xsmb": ("Xổ số Miền Bắc (XSMB)", "https://xskt.com.vn/rss-feed/mien-bac-xsmb.rss"),
    "miền trung": ("Xổ số Miền Trung (XSMT)", "https://xskt.com.vn/rss-feed/mien-trung-xsmt.rss"),
    "xsmt": ("Xổ số Miền Trung (XSMT)", "https://xskt.com.vn/rss-feed/mien-trung-xsmt.rss"),
    "miền nam": ("Xổ số Miền Nam (XSMN)", "https://xskt.com.vn/rss-feed/mien-nam-xsmn.rss"),
    "xsmn": ("Xổ số Miền Nam (XSMN)", "https://xskt.com.vn/rss-feed/mien-nam-xsmn.rss"),
}


async def tool_get_lottery_result(region: str = "miền bắc") -> str:
    r_low = (region or "miền bắc").strip().lower()
    label, url = LOTTERY_FEEDS["miền bắc"]
    for k, val in LOTTERY_FEEDS.items():
        if k in r_low:
            label, url = val
            break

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


async def tool_read_vietnamese_poem(poem_name: str) -> str:
    clean_q = re.sub(r"(?i)\b(đọc|ngâm|bài thơ|thơ|của|cho mình nghe|cho tôi nghe)\b", "", poem_name or "").strip()
    if not clean_q:
        clean_q = (poem_name or "").strip()

    async with httpx.AsyncClient(timeout=8.0, headers=WIKI_HEADERS) as client:
        r = await client.get(
            "https://vi.wikisource.org/w/api.php",
            params={"action": "query", "list": "search", "srsearch": clean_q, "format": "json", "srlimit": 4},
        )
        hits = (r.json() or {}).get("query", {}).get("search", [])
        for hit in hits:
            title = hit.get("title", "")
            r2 = await client.get(
                "https://vi.wikisource.org/w/api.php",
                params={"action": "parse", "page": title, "prop": "text", "format": "json"},
            )
            html = ((r2.json() or {}).get("parse", {}).get("text", {}) or {}).get("*", "")
            if not html:
                continue
            soup = BeautifulSoup(html, "html.parser")
            for tag in soup.select(".ws-header, .headertemplate, .footertemplate, .mw-editsection, table, style, script, .noprint, sup, .reference"):
                tag.decompose()
            poem_el = soup.select_one(".poem") or soup
            for br in poem_el.find_all("br"):
                br.replace_with("\n")
            lines = []
            for ln in poem_el.get_text(" ", strip=False).splitlines():
                s = re.sub(r"\s+", " ", ln).strip()
                if s and not s.startswith("↑") and not s.startswith("["):
                    lines.append(s)
            if len(lines) >= 4:
                return f"Nguyên văn bài thơ {title}:\n" + "\n".join(lines[:24])
    return f"Không tìm thấy nguyên văn bài thơ '{clean_q}' trên Wikisource Tiếng Việt."


async def tool_search_knowledge_vn(query: str) -> str:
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
                rs = await client.get(
                    f"https://vi.wikipedia.org/api/rest_v1/page/summary/{httpx.URL(top_title)}"
                )
                if rs.status_code == 200:
                    extract = (rs.json() or {}).get("extract")
                    if extract:
                        snippets.append(f"[Wikipedia - {top_title}]: {extract}")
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


def format_shop_catalog_response(shop_profile: dict[str, Any], keyword: str = "") -> str:
    if not shop_profile or not (shop_profile.get("shop_name") or shop_profile.get("products")):
        return "Chủ robot hiện chưa nhập thông tin cửa hàng hoặc danh sách sản phẩm trên trang quản lý MCP."

    lines = [
        f"🏪 Tên cửa hàng / Thương hiệu: {shop_profile.get('shop_name', 'Chưa đặt tên')}",
    ]
    if shop_profile.get("slogan"):
        lines.append(f"• Giới thiệu: {shop_profile['slogan']}")
    if shop_profile.get("hotline"):
        lines.append(f"• Hotline / Zalo liên hệ: {shop_profile['hotline']}")
    if shop_profile.get("address"):
        lines.append(f"• Địa chỉ: {shop_profile['address']}")
    if shop_profile.get("policy"):
        lines.append(f"• Chính sách bảo hành & Ưu đãi: {shop_profile['policy']}")

    products_raw = (shop_profile.get("products") or "").strip()
    if products_raw:
        kw = (keyword or "").strip().lower()
        prod_lines = [ln.strip() for ln in products_raw.splitlines() if ln.strip()]
        if kw and kw not in ("all", "tất cả"):
            matched = [ln for ln in prod_lines if kw in ln.lower()]
            if matched:
                lines.append(f"\n📦 Sản phẩm khớp với '{keyword}':\n" + "\n".join(f"  - {m}" for m in matched))
            else:
                lines.append("\n📦 Toàn bộ danh mục sản phẩm của shop:\n" + "\n".join(f"  - {m}" for m in prod_lines))
        else:
            lines.append("\n📦 Danh sách sản phẩm & Bảng giá của shop:\n" + "\n".join(f"  - {m}" for m in prod_lines))

    return "\n".join(lines)


def build_mcp_tools_schema(shop_profile: dict[str, Any] | None = None) -> list[dict[str, Any]]:
    shop_name = (shop_profile or {}).get("shop_name") or "cửa hàng của chủ robot"
    tools = [
        {
            "name": "get_gold_price",
            "description": "Tra cứu bảng giá vàng hôm nay tại Việt Nam (vàng miếng SJC, vàng nhẫn 9999 SJC, DOJI, PNJ theo chỉ và theo lượng). Luôn gọi công cụ này khi người dùng hỏi giá vàng.",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "brand": {
                        "type": "string",
                        "description": "Thương hiệu vàng cần xem ('SJC', 'DOJI', 'PNJ' hoặc 'all' để xem tất cả).",
                    }
                },
            },
        },
        {
            "name": "get_fuel_price",
            "description": "Tra cứu bảng giá bán lẻ xăng dầu Petrolimex mới nhất hôm nay tại Việt Nam (Xăng RON 95, E5 RON 92, Dầu Diesel).",
            "inputSchema": {"type": "object", "properties": {}},
        },
        {
            "name": "get_vn_weather",
            "description": "Xem thời tiết hiện tại và dự báo 3 ngày tới (nhiệt độ, độ ẩm, khả năng mưa) tại bất kỳ tỉnh/thành phố nào ở Việt Nam hoặc thế giới.",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "location": {
                        "type": "string",
                        "description": "Tên tỉnh/thành phố (ví dụ: 'Hà Nội', 'TP. Hồ Chí Minh', 'Đà Nẵng', 'Bắc Ninh').",
                    }
                },
            },
        },
        {
            "name": "get_exchange_rate",
            "description": "Tra cứu tỷ giá ngoại tệ ngân hàng Vietcombank (USD, EUR, JPY, KRW, GBP...) sang VNĐ và giá tiền điện tử (BTC, ETH).",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "currency": {
                        "type": "string",
                        "description": "Mã tiền tệ (ví dụ: 'USD', 'JPY', 'EUR', 'KRW', 'BTC' hoặc 'ALL').",
                    }
                },
            },
        },
        {
            "name": "get_lunar_calendar",
            "description": "Xem lịch Âm Việt Nam hôm nay hoặc ngày bất kỳ, ngày Can Chi, giờ hoàng đạo và đếm ngược còn bao nhiêu ngày nữa đến Tết Nguyên Đán.",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "solar_date": {
                        "type": "string",
                        "description": "Ngày dương lịch định dạng DD/MM/YYYY (để trống nếu hỏi hôm nay).",
                    }
                },
            },
        },
        {
            "name": "get_vn_news",
            "description": "Đọc tin tức thời sự nóng mới nhất trong ngày tại Việt Nam từ báo VnExpress.",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "topic": {
                        "type": "string",
                        "description": "Chủ đề tin tức: 'mới nhất', 'thời sự', 'kinh doanh', 'công nghệ', 'thế giới', 'thể thao', 'giải trí', 'sức khỏe'.",
                    }
                },
            },
        },
        {
            "name": "get_lottery_result",
            "description": "Tra cứu kết quả Xổ số Kiến thiết mới nhất hôm nay (Miền Bắc XSMB, Miền Trung XSMT, Miền Nam XSMN).",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "region": {
                        "type": "string",
                        "description": "Miền cần tra cứu: 'miền bắc', 'miền trung', hoặc 'miền nam'.",
                    }
                },
            },
        },
        {
            "name": "read_vietnamese_poem",
            "description": "Tìm và đọc chính xác nguyên văn các bài thơ Việt Nam (như Sóng, Tây Tiến, Việt Bắc, Bếp Lửa, Qua Đèo Ngang...).",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "poem_name": {"type": "string", "description": "Tên bài thơ cần đọc."}
                },
                "required": ["poem_name"],
            },
        },
        {
            "name": "search_knowledge_vn",
            "description": "Tra cứu thông tin bách khoa, tiểu sử, lịch sử, địa lý, sự kiện mới trên Wikipedia Tiếng Việt và Google News.",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "Từ khóa cần tìm kiếm."}
                },
                "required": ["query"],
            },
        },
        {
            "name": "get_shop_info_and_products",
            "description": (
                f"Lấy thông tin giới thiệu cửa hàng, hotline, chính sách bảo hành, khuyến mãi và bảng giá sản phẩm của {shop_name}. "
                "LUÔN gọi công cụ này khi khách hỏi shop bán gì, giá sản phẩm bao nhiêu, tư vấn mua hàng hoặc thông tin liên hệ."
            ),
            "inputSchema": {
                "type": "object",
                "properties": {
                    "keyword": {
                        "type": "string",
                        "description": "Tên sản phẩm cụ thể khách hỏi (để trống nếu khách hỏi chung shop bán những gì).",
                    }
                },
            },
        },
    ]
    return tools


async def execute_mcp_tool(name: str, arguments: dict[str, Any] | None, shop_profile: dict[str, Any] | None = None) -> str:
    args = arguments or {}
    if name == "get_gold_price":
        return await tool_get_gold_price(args.get("brand", "all"))
    if name == "get_fuel_price":
        return await tool_get_fuel_price()
    if name == "get_vn_weather":
        return await tool_get_vn_weather(args.get("location", "Hà Nội"))
    if name == "get_exchange_rate":
        return await tool_get_exchange_rate(args.get("currency", "USD"))
    if name == "get_lunar_calendar":
        return await tool_get_lunar_calendar(args.get("solar_date", ""))
    if name == "get_vn_news":
        return await tool_get_vn_news(args.get("topic", "mới nhất"))
    if name == "get_lottery_result":
        return await tool_get_lottery_result(args.get("region", "miền bắc"))
    if name == "read_vietnamese_poem":
        return await tool_read_vietnamese_poem(args.get("poem_name", ""))
    if name == "search_knowledge_vn":
        return await tool_search_knowledge_vn(args.get("query", ""))
    if name == "get_shop_info_and_products":
        return format_shop_catalog_response(shop_profile or {}, args.get("keyword", ""))
    raise ValueError(f"Unknown tool: {name}")
