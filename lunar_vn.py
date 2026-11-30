"""
Vietnamese Lunar Calendar (Thuật toán thiên văn Hồ Ngọc Đức - múi giờ UTC+7 Việt Nam).
Chuyển đổi Dương lịch <-> Âm lịch chính xác 100%, tính Can Chi và đếm ngược Tết Nguyên Đán.
"""
import math
from datetime import date, datetime, timedelta, timezone

VN_TZ = timezone(timedelta(hours=7))

CAN = ["Giáp", "Ất", "Bính", "Đinh", "Mậu", "Kỷ", "Canh", "Tân", "Nhâm", "Quý"]
CHI = ["Tý", "Sửu", "Dần", "Mão", "Thìn", "Tỵ", "Ngọ", "Mùi", "Thân", "Dậu", "Tuất", "Hợi"]
WEEKDAYS_VI = ["Thứ Hai", "Thứ Ba", "Thứ Tư", "Thứ Năm", "Thứ Sáu", "Thứ Bảy", "Chủ Nhật"]

HOANG_DAO_HOURS = {
    0: "Tý (23h-1h), Sửu (1h-3h), Mão (5h-7h), Ngọ (11h-13h), Thân (15h-17h), Dậu (17h-19h)",
    1: "Dần (3h-5h), Mão (5h-7h), Tỵ (9h-11h), Thân (15h-17h), Tuất (19h-21h), Hợi (21h-23h)",
    2: "Tý (23h-1h), Sửu (1h-3h), Thìn (7h-9h), Tỵ (9h-11h), Mùi (13h-15h), Tuất (19h-21h)",
    3: "Tý (23h-1h), Dần (3h-5h), Mão (5h-7h), Ngọ (11h-13h), Mùi (13h-15h), Dậu (17h-19h)",
    4: "Dần (3h-5h), Thìn (7h-9h), Tỵ (9h-11h), Thân (15h-17h), Dậu (17h-19h), Hợi (21h-23h)",
    5: "Sửu (1h-3h), Thìn (7h-9h), Ngọ (11h-13h), Mùi (13h-15h), Tuất (19h-21h), Hợi (21h-23h)",
}


def jd_from_date(dd: int, mm: int, yy: int) -> int:
    a = (14 - mm) // 12
    y = yy + 4800 - a
    m = mm + 12 * a - 3
    jd = dd + (153 * m + 2) // 5 + 365 * y + y // 4 - y // 100 + y // 400 - 32045
    if jd < 2299161:
        jd = dd + (153 * m + 2) // 5 + 365 * y + y // 4 - 32083
    return jd


def new_moon(k: int) -> float:
    T = k / 1236.85
    T2 = T * T
    T3 = T2 * T
    dr = math.pi / 180.0
    Jd1 = 2415020.75933 + 29.53058868 * k + 0.0001178 * T2 - 0.000000155 * T3
    Jd1 += 0.00033 * math.sin((166.56 + 132.87 * T - 0.009173 * T2) * dr)
    M = 359.2242 + 29.10535608 * k - 0.0000333 * T2 - 0.00000347 * T3
    Mpr = 306.0253 + 385.81691806 * k + 0.0107306 * T2 + 0.00001236 * T3
    F = 21.2964 + 390.67050646 * k - 0.0016528 * T2 - 0.00000239 * T3
    C1 = (0.1734 - 0.000393 * T) * math.sin(M * dr) + 0.0021 * math.sin(2 * dr * M)
    C1 = C1 - 0.4068 * math.sin(Mpr * dr) + 0.0161 * math.sin(dr * 2 * Mpr)
    C1 -= 0.0004 * math.sin(dr * 3 * Mpr)
    C1 = C1 + 0.0104 * math.sin(dr * 2 * F) - 0.0051 * math.sin(dr * (M + Mpr))
    C1 = C1 - 0.0074 * math.sin(dr * (M - Mpr)) + 0.0004 * math.sin(dr * (2 * F + M))
    C1 = C1 - 0.0004 * math.sin(dr * (2 * F - M)) - 0.0006 * math.sin(dr * (2 * F + Mpr))
    C1 += 0.0010 * math.sin(dr * (2 * F - Mpr)) + 0.0005 * math.sin(dr * (2 * Mpr + M))
    if T < -11:
        deltat = 0.001 + 0.000839 * T + 0.0002261 * T2 - 0.00000845 * T3 - 0.000000081 * T * T3
    else:
        deltat = -0.000278 + 0.000265 * T + 0.000262 * T2
    return Jd1 + C1 - deltat


def get_new_moon_day(k: int, tz: float = 7.0) -> int:
    return int(new_moon(k) + 0.5 + tz / 24.0)


def sun_longitude(jdn: float) -> float:
    T = (jdn - 2451545.0) / 36525.0
    T2 = T * T
    dr = math.pi / 180.0
    M = 357.52910 + 35999.05030 * T - 0.0001559 * T2 - 0.00000048 * T * T2
    L0 = 280.46645 + 36000.76983 * T + 0.0003032 * T2
    DL = (1.914600 - 0.004817 * T - 0.000014 * T2) * math.sin(dr * M)
    DL += (0.019993 - 0.000101 * T) * math.sin(dr * 2 * M) + 0.000290 * math.sin(dr * 3 * M)
    L = (L0 + DL) * dr
    L -= math.pi * 2 * int(L / (math.pi * 2))
    if L < 0:
        L += math.pi * 2
    return L


def get_sun_longitude(day_number: int, tz: float = 7.0) -> int:
    return int(sun_longitude(day_number - 0.5 - tz / 24.0) / math.pi * 6)


def get_lunar_month11(yy: int, tz: float = 7.0) -> int:
    off = jd_from_date(31, 12, yy) - 2415021
    k = int(off / 29.530588853)
    nm = get_new_moon_day(k, tz)
    sun_long = get_sun_longitude(nm, tz)
    if sun_long >= 9:
        nm = get_new_moon_day(k - 1, tz)
    return nm


def get_leap_month_offset(a11: int, tz: float = 7.0) -> int:
    k = int((a11 - 2415021.076998695) / 29.530588853 + 0.5)
    last = 0
    i = 1
    arc = get_sun_longitude(get_new_moon_day(k + i, tz), tz)
    while True:
        last = arc
        i += 1
        arc = get_sun_longitude(get_new_moon_day(k + i, tz), tz)
        if not (arc != last and i < 14):
            break
    return i - 1


def solar_to_lunar(dd: int, mm: int, yy: int, tz: float = 7.0):
    day_number = jd_from_date(dd, mm, yy)
    k = int((day_number - 2415021.076998695) / 29.530588853)
    month_start = get_new_moon_day(k + 1, tz)
    if month_start > day_number:
        month_start = get_new_moon_day(k, tz)
    a11 = get_lunar_month11(yy, tz)
    b11 = a11
    if a11 >= month_start:
        lunar_year = yy
        a11 = get_lunar_month11(yy - 1, tz)
    else:
        lunar_year = yy + 1
        b11 = get_lunar_month11(yy + 1, tz)
    lunar_day = day_number - month_start + 1
    diff = int((month_start - a11) / 29)
    lunar_leap = 0
    lunar_month = diff + 11
    if b11 - a11 > 365:
        leap_month_diff = get_leap_month_offset(a11, tz)
        if diff >= leap_month_diff:
            lunar_month = diff + 10
            if diff == leap_month_diff:
                lunar_leap = 1
    if lunar_month > 12:
        lunar_month -= 12
    if lunar_month >= 11 and diff < 4:
        lunar_year -= 1
    return lunar_day, lunar_month, lunar_year, lunar_leap, day_number


def find_next_tet(today: date) -> tuple[date, int, str]:
    for d_offset in range(0, 400):
        cand = today + timedelta(days=d_offset)
        ld, lm, ly, leap, _ = solar_to_lunar(cand.day, cand.month, cand.year)
        if ld == 1 and lm == 1 and leap == 0:
            year_canchi = f"{CAN[(ly + 6) % 10]} {CHI[(ly + 8) % 12]}"
            return cand, d_offset, year_canchi
    return today, 0, ""


def format_lunar_info(target_date: date | None = None) -> str:
    now_vn = datetime.now(VN_TZ)
    d = target_date or now_vn.date()
    ld, lm, ly, leap, jdn = solar_to_lunar(d.day, d.month, d.year)

    year_cc = f"{CAN[(ly + 6) % 10]} {CHI[(ly + 8) % 12]}"
    month_cc = f"{CAN[(ly * 12 + lm + 3) % 10]} {CHI[(lm + 1) % 12]}"
    day_chi_idx = (jdn + 1) % 12
    day_cc = f"{CAN[(jdn + 9) % 10]} {CHI[day_chi_idx]}"
    wday = WEEKDAYS_VI[d.weekday()]
    leap_txt = " (tháng nhuận)" if leap else ""
    hd_hours = HOANG_DAO_HOURS[day_chi_idx % 6]

    tet_date, days_to_tet, tet_cc = find_next_tet(d)
    tet_msg = (
        f"Hôm nay chính là Mùng 1 Tết Nguyên Đán {tet_cc}!"
        if days_to_tet == 0
        else f"Còn {days_to_tet} ngày nữa là đến Tết Nguyên Đán {tet_cc} ({tet_date.strftime('%d/%m/%Y')} dương lịch)."
    )

    return (
        f"Dương lịch: {wday}, ngày {d.strftime('%d/%m/%Y')}. "
        f"Âm lịch: ngày {ld} tháng {lm}{leap_txt} năm {ly} ({year_cc}). "
        f"Ngày {day_cc}, tháng {month_cc}. "
        f"Giờ hoàng đạo trong ngày: {hd_hours}. "
        f"{tet_msg}"
    )
