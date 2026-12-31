"""
Tuya Smart / Smart Life Smart Home Controller for XiaoZhi Vietnam MCP Hub.
- Su dung giao thuc chinh thuc tuya-device-sharing-sdk (giong Home Assistant Tuya integration):
  * Mien phi 0d/thang vinh vien (khong het han trial 1 thang nhu iot.tuya.com).
  * Ho tro ca app Smart Life va Tuya Smart qua quet ma QR (khong can tao tai khoan Developer phuc tap).
  * Da nguoi dung (multi-tenant): moi robot co tai khoan Tuya rieng biet, luu tu dong trong tenants.json + GitHub Gist.
  * Tu dong lam moi (refresh) access_token va luu nguoc vao storage.
  * Che do REST thuan (khong mo MQTT ngam) nen sieu nhe RAM tren Render Free, phan hoi bat/tat < 300ms.
"""

from __future__ import annotations

import asyncio
from difflib import SequenceMatcher
import json
import logging
import re
import time
import unicodedata
from typing import Any, Callable, Coroutine

logger = logging.getLogger("XiaoZhiTuyaSmartHome")

try:
    import segno
except Exception:
    segno = None

try:
    from tuya_sharing import (
        CustomerDevice,
        LoginControl,
        Manager,
        SharingTokenListener,
    )
    TUYA_SDK_AVAILABLE = True
except Exception as e:
    logger.warning("tuya-device-sharing-sdk chua duoc cai dat: %s", e)
    TUYA_SDK_AVAILABLE = False
    CustomerDevice = Any  # type: ignore
    LoginControl = None  # type: ignore
    Manager = None  # type: ignore
    SharingTokenListener = object  # type: ignore


TUYA_CLIENT_ID = "HA_3y9q4ak7g4ephrvke"
TUYA_SCHEMA = "haauthorize"
TUYA_QR_PREFIX = "tuyaSmart--qrLogin?token="

# Cac DP phu KHONG phai cong tac nguon chinh
_AUX_SWITCH_EXCLUDES = (
    "backlight",
    "inching",
    "child_lock",
    "lock",
    "do_not_disturb",
    "countdown",
    "relay_status",
    "light_mode",
    "indicator",
    "overcharge",
    "cycle_time",
    "random_time",
    "add_ele",
    "cur_current",
    "cur_power",
    "cur_voltage",
    "fault",
    "switch_type",
)

# Danh muc thuong la den / cong tac chieu sang (de ho tro "tat het den")
_LIGHT_CATEGORIES = {"dj", "dd", "fwd", "xdd", "dc", "tgq", "tgkg", "tyndj", "mbd", "ykq"}
_SWITCH_CATEGORIES = {"kg", "cz", "pc", "dlq", "tdq", "clkg"}


def normalize_vn(text: str) -> str:
    """Chuan hoa tieng Viet khong dau, chu thuong, loai ky tu thua de so khop ten thiet bi."""
    s = (text or "").strip().lower()
    s = s.replace("đ", "d").replace("Đ", "d")
    s = unicodedata.normalize("NFD", s)
    s = "".join(ch for ch in s if unicodedata.category(ch) != "Mn")
    # Tach ranh gioi giua chu Latin/so va chu Han (vd: 'T34-MINI通断器' -> 't34 mini 通断器')
    s = re.sub(r"([a-z0-9])([\u4e00-\u9fff])", r"\1 \2", s)
    s = re.sub(r"([\u4e00-\u9fff])([a-z0-9])", r"\1 \2", s)
    # Thay gach ngang / gach duoi / dau cham bang khoang trang
    s = re.sub(r"[^a-z0-9\u4e00-\u9fff]+", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def extract_channel_number(query: str) -> int | None:
    """Trich xuat so kenh / nut (vd: 'nut 2', 'kenh 1', 'o 3', 'cong tac 2') neu nguoi dung chi dinh."""
    q = normalize_vn(query)
    m = re.search(r"\b(?:nut|kenh|cong|o|so|ch|channel|switch)\s*([1-8])\b", q)
    if m:
        return int(m.group(1))
    return None


def is_bulk_all_query(query: str) -> tuple[bool, bool]:
    """
    Tra ve (is_all, lights_only):
    - 'tat ca', 'het', 'toan bo', 'ca nha', 'moi thiet bi' -> (True, False)
    - 'tat ca den', 'het den', 'toan bo den' -> (True, True)
    """
    q = normalize_vn(query)
    if not q:
        return False, False
    has_all = any(
        kw in q
        for kw in ("tat ca", "toan bo", "het ", " het", "ca nha", "moi thiet bi", "all")
    ) or q in ("het", "all", "tat ca")
    if not has_all:
        return False, False
    lights_only = "den" in q or "light" in q or "bong" in q
    return True, lights_only


def detect_switch_dps(device: Any, channel: int | None = None) -> list[str]:
    """Tu dong tim ma DP bat/tat nguon chinh cua thiet bi Tuya (switch_1, switch_led, switch, power...)."""
    func_map = getattr(device, "function", None) or {}
    status_map = getattr(device, "status", None) or {}

    def _is_power_switch_code(code: str, is_bool: bool) -> bool:
        if not is_bool:
            return False
        cl = code.lower()
        if any(ex in cl for ex in _AUX_SWITCH_EXCLUDES):
            return False
        if cl in ("switch", "switch_led", "led_switch", "power", "switch_on", "switch_all", "master_switch"):
            return True
        if re.fullmatch(r"switch_\d+", cl) or re.fullmatch(r"switch_led_\d+", cl) or re.fullmatch(r"switch_usb\d*", cl):
            return True
        return cl.startswith("switch")

    candidates: list[str] = []
    # Uu tien 1: tu function schema (writable DPs)
    for code, fn in func_map.items():
        ftype = str(getattr(fn, "type", "") or "").lower()
        if _is_power_switch_code(code, ftype == "boolean"):
            candidates.append(code)

    # Uu tien 2: fallback tu status map neu function trong
    if not candidates:
        for code, val in status_map.items():
            if _is_power_switch_code(code, isinstance(val, bool)):
                candidates.append(code)

    if not candidates:
        return []

    # Sap xep uu tien switch_led -> switch -> switch_1..N
    def _sort_key(c: str) -> tuple[int, str]:
        cl = c.lower()
        if cl == "switch_led":
            return (0, cl)
        if cl == "switch":
            return (1, cl)
        m = re.fullmatch(r"switch_(\d+)", cl)
        if m:
            return (2, f"{int(m.group(1)):02d}")
        return (3, cl)

    candidates = sorted(set(candidates), key=_sort_key)

    if channel is not None:
        ch_exact = [
            c for c in candidates
            if c.lower() in (f"switch_{channel}", f"switch_led_{channel}", f"switch_usb{channel}")
        ]
        if ch_exact:
            return ch_exact

    # Neu thiet bi co ca switch_all/master_switch va switch_1..N, dung switch_1..N de dong bo trang thai tung kenh
    numbered = [c for c in candidates if re.fullmatch(r"switch_\d+", c.lower())]
    if numbered and len(candidates) > len(numbered):
        non_master = [c for c in candidates if c.lower() not in ("switch_all", "master_switch")]
        if non_master:
            return non_master

    return candidates


def detect_brightness_dp(device: Any) -> tuple[str | None, int, int]:
    """Tim DP do sang den va khoang min/max (thuong bright_value_v2: 10..1000 hoac bright_value: 25..255)."""
    func_map = getattr(device, "function", None) or {}
    status_map = getattr(device, "status", None) or {}
    for code in ("bright_value_v2", "bright_value", "brightness"):
        if code in func_map:
            fn = func_map[code]
            vmin, vmax = (10, 1000) if "v2" in code else (25, 255)
            try:
                raw_vals = getattr(fn, "values", "") or ""
                if isinstance(raw_vals, str) and raw_vals.strip().startswith("{"):
                    parsed = json.loads(raw_vals)
                    vmin = int(parsed.get("min", vmin))
                    vmax = int(parsed.get("max", vmax))
            except Exception:
                pass
            return code, vmin, vmax
        if code in status_map and isinstance(status_map[code], (int, float)):
            return code, (10 if "v2" in code else 25), (1000 if "v2" in code else 255)
    return None, 10, 1000


def detect_temp_dp(device: Any) -> tuple[str | None, int, int, int]:
    """Tim DP nhiet do (temp_set / set_temp), tra ve (code, min, max, scale)."""
    func_map = getattr(device, "function", None) or {}
    status_map = getattr(device, "status", None) or {}
    for code in ("temp_set", "set_temp", "temp_set_f"):
        if code in func_map:
            fn = func_map[code]
            vmin, vmax, scale = 16, 30, 0
            try:
                raw_vals = getattr(fn, "values", "") or ""
                if isinstance(raw_vals, str) and raw_vals.strip().startswith("{"):
                    parsed = json.loads(raw_vals)
                    vmin = int(parsed.get("min", vmin))
                    vmax = int(parsed.get("max", vmax))
                    scale = int(parsed.get("scale", 0))
            except Exception:
                pass
            return code, vmin, vmax, scale
        if code in status_map and isinstance(status_map[code], (int, float)):
            return code, 16, 30, 0
    return None, 16, 30, 0


def format_device_state(device: Any) -> str:
    """Tom tat trang thai ON/OFF cua thiet bi bang tieng Viet."""
    online = bool(getattr(device, "online", False))
    status = getattr(device, "status", None) or {}
    dps = detect_switch_dps(device)
    parts: list[str] = []
    if dps:
        if len(dps) == 1:
            val = status.get(dps[0])
            parts.append("ĐANG BẬT" if val is True else ("ĐANG TẮT" if val is False else "Không rõ"))
        else:
            sub = []
            for idx, dp in enumerate(dps, 1):
                val = status.get(dp)
                st = "Bật" if val is True else ("Tắt" if val is False else "?")
                sub.append(f"nút {idx}:{st}")
            parts.append(", ".join(sub))
    b_dp, b_min, b_max = detect_brightness_dp(device)
    if b_dp and b_dp in status and isinstance(status[b_dp], (int, float)) and b_max > b_min:
        pct = round((status[b_dp] - b_min) * 100 / (b_max - b_min))
        pct = max(0, min(100, pct))
        parts.append(f"sáng {pct}%")
    if not online:
        parts.append("Offline/mất điện")
    return " | ".join(parts) if parts else ("Online" if online else "Offline")


def match_devices(devices: list[Any], query: str, aliases: dict[str, str] | None = None) -> list[Any]:
    """So khop ten thiet bi Tuya bang tieng Viet khong dau + fuzzy matching + biet danh."""
    if not devices:
        return []
    q_norm = normalize_vn(query)
    if not q_norm:
        return []

    is_all, lights_only = is_bulk_all_query(query)
    if is_all:
        if lights_only:
            filtered = [
                d for d in devices
                if (getattr(d, "category", "") in _LIGHT_CATEGORIES)
                or ("den" in normalize_vn(getattr(d, "name", "")))
                or ("light" in normalize_vn(getattr(d, "name", "")))
                or ("lamp" in normalize_vn(getattr(d, "name", "")))
            ]
            return filtered if filtered else list(devices)
        return list(devices)

    # Bo cac tu dung chung (nhung giu lai neu bo xong rong)
    q_clean = re.sub(r"\b(?:nut|kenh|so|o|ch|channel)\s*[1-8]\b", "", q_norm).strip()
    q_clean = re.sub(r"\b(?:bat|tat|mo|dong|dao|kiem tra|trang thai|thiet bi|cai|chiec|giup|ho|di|nha|nhe)\b", "", q_clean).strip()
    q_clean = re.sub(r"\s+", " ", q_clean).strip()
    effective_q = q_clean or q_norm

    # Tao bien the core_q bo tien to loai thiet bi (vd: 'cong tac t34' -> 't34', 'bong den phong ngu' -> 'phong ngu')
    core_q = re.sub(r"\b(?:cong tac|o cam|bong|may|bo)\b", "", effective_q).strip()
    core_q = re.sub(r"\s+", " ", core_q).strip()
    query_variants = [effective_q]
    if core_q and core_q != effective_q and len(core_q) >= 2:
        query_variants.append(core_q)

    # Chuan hoa biet danh (device_id -> alias_str)
    alias_map = aliases or {}

    scored: list[tuple[float, Any]] = []

    for dev in devices:
        raw_name = str(getattr(dev, "name", "") or "")
        dev_id = str(getattr(dev, "id", "") or "")
        prod_name = str(getattr(dev, "product_name", "") or "")
        alias_name = str(alias_map.get(dev_id, "") or "")

        cand_texts = [normalize_vn(raw_name)]
        if alias_name:
            cand_texts.append(normalize_vn(alias_name))
        if prod_name:
            cand_texts.append(normalize_vn(prod_name))

        best = 0.0
        for q_idx, qv in enumerate(query_variants):
            q_weight = 1.0 if q_idx == 0 else 0.94
            q_tokens = set(qv.split())
            for idx, cand in enumerate(cand_texts):
                if not cand:
                    continue
                weight = (1.0 if idx <= 1 else 0.72) * q_weight
                if qv == cand:
                    score = 1.0 * weight
                elif qv in cand:
                    ratio = len(qv) / max(len(cand), 1)
                    score = (0.86 + 0.12 * ratio) * weight
                elif cand in qv and len(cand) >= 3:
                    score = 0.85 * weight
                else:
                    c_tokens = set(cand.split())
                    overlap = len(q_tokens & c_tokens)
                    soft_hits = 0
                    for qt in q_tokens:
                        if len(qt) < 2:
                            continue
                        if any(qt in ct or ct in qt for ct in c_tokens if len(ct) >= 2):
                            soft_hits += 1
                    tok_score = 0.0
                    if q_tokens:
                        tok_score = max(overlap / len(q_tokens), 0.9 * soft_hits / len(q_tokens))
                    seq_score = SequenceMatcher(None, qv, cand).ratio()
                    score = max(tok_score * 0.88, seq_score * 0.85) * weight

                if score > best:
                    best = score

        if best >= 0.45:
            scored.append((best, dev))

    if not scored:
        return []

    scored.sort(key=lambda x: x[0], reverse=True)
    top_score = scored[0][0]
    # Chi tra ve 1 thiet bi khop nhat neu no vuot troi; neu nhieu thiet bi gan nhau (vd cung 0.85+) lay top 1
    if top_score >= 0.50:
        return [scored[0][1]]
    return []


def match_scene(scenes: list[Any], query: str) -> Any | None:
    """So khop kich ban Tap-to-Run (Smart) trong app Smart Life."""
    if not scenes:
        return None
    q = normalize_vn(query)
    if not q:
        return None
    q = re.sub(r"\b(?:kich ban|che do|scene|bat|chay|kich hoat)\b", "", q).strip() or q
    best_score = 0.0
    best_scene = None
    q_tokens = set(q.split())
    for sc in scenes:
        name = normalize_vn(str(getattr(sc, "name", "") or ""))
        if not name:
            continue
        if q == name:
            return sc
        if q in name or name in q:
            score = 0.90
        else:
            c_tokens = set(name.split())
            tok = (len(q_tokens & c_tokens) / max(len(q_tokens), 1)) if q_tokens else 0.0
            seq = SequenceMatcher(None, q, name).ratio()
            score = max(tok * 0.88, seq * 0.85)
        if score > best_score:
            best_score = score
            best_scene = sc
    return best_scene if best_score >= 0.50 else None


def make_qr_svg_data_uri(qr_text: str) -> str:
    """Tao anh QR SVG data-URI cuc net ngay tai server (khong gui token qua web thu 3)."""
    if segno is None:
        return ""
    try:
        qr = segno.make(qr_text, error="m")
        return qr.svg_data_uri(scale=6, border=2, dark="#0f172a", light="#ffffff")
    except Exception as e:
        logger.warning("Failed to build QR SVG: %s", e)
        return ""


class _TenantTokenListener(SharingTokenListener):  # type: ignore
    def __init__(self, on_update: Callable[[dict[str, Any]], None]):
        super().__init__()
        self._on_update = on_update

    def update_token(self, token_info: dict[str, Any]):
        try:
            self._on_update(dict(token_info))
        except Exception as e:
            logger.warning("Token update listener error: %s", e)


class TuyaSmartHomeHub:
    """Quan ly ket noi Tuya Smart / Smart Life rieng biet cho tung robot (multi-tenant)."""

    def __init__(
        self,
        get_worker_fn: Callable[[str], Any],
        persist_fn: Callable[[], Coroutine[Any, Any, None]],
    ) -> None:
        self._get_worker = get_worker_fn
        self._persist_fn = persist_fn
        self._managers: dict[str, Any] = {}
        self._last_sync: dict[str, float] = {}
        self._scenes_cache: dict[str, list[Any]] = {}
        self._locks: dict[str, asyncio.Lock] = {}

    def _get_lock(self, tid: str) -> asyncio.Lock:
        lk = self._locks.get(tid)
        if lk is None:
            lk = asyncio.Lock()
            self._locks[tid] = lk
        return lk

    def invalidate_tenant(self, tid: str) -> None:
        self._managers.pop(tid, None)
        self._last_sync.pop(tid, None)
        self._scenes_cache.pop(tid, None)

    async def start_qr_login(self, user_code: str) -> dict[str, Any]:
        if not TUYA_SDK_AVAILABLE:
            return {"ok": False, "error": "Server chưa cài thư viện tuya-device-sharing-sdk."}
        uc = (user_code or "").strip()
        if len(uc) < 4 or len(uc) > 64:
            return {"ok": False, "error": "Mã người dùng (User Code) không hợp lệ. Vào app Smart Life → Tôi → Cài đặt → Tài khoản & Bảo mật → Mã người dùng."}

        def _req():
            lc = LoginControl()
            return lc.qr_code(TUYA_CLIENT_ID, TUYA_SCHEMA, uc)

        try:
            resp = await asyncio.to_thread(_req)
        except Exception as e:
            return {"ok": False, "error": f"Không gọi được máy chủ Tuya: {e}"}

        if not isinstance(resp, dict) or not resp.get("success"):
            msg = (resp or {}).get("msg") if isinstance(resp, dict) else str(resp)
            code = (resp or {}).get("code") if isinstance(resp, dict) else ""
            return {"ok": False, "error": f"Tuya từ chối tạo QR ({code}): {msg}. Hãy kiểm tra lại Mã người dùng (User Code)."}

        qr_token = str((resp.get("result") or {}).get("qrcode") or "").strip()
        if not qr_token:
            return {"ok": False, "error": "Tuya không trả về mã QR."}

        qr_text = f"{TUYA_QR_PREFIX}{qr_token}"
        return {
            "ok": True,
            "qr_token": qr_token,
            "qr_text": qr_text,
            "qr_svg": make_qr_svg_data_uri(qr_text),
        }

    async def poll_qr_login(self, tid: str, user_code: str, qr_token: str) -> dict[str, Any]:
        if not TUYA_SDK_AVAILABLE:
            return {"ok": False, "error": "Server chưa cài thư viện tuya-device-sharing-sdk."}
        worker = self._get_worker(tid)
        if worker is None:
            return {"ok": False, "error": "Không tìm thấy thiết bị robot."}
        uc = (user_code or "").strip()
        tok = (qr_token or "").strip()
        if not uc or not tok:
            return {"ok": False, "error": "Thiếu user_code hoặc qr_token."}

        def _poll():
            lc = LoginControl()
            return lc.login_result(tok, TUYA_CLIENT_ID, uc)

        try:
            success, info = await asyncio.to_thread(_poll)
        except Exception as e:
            return {"ok": False, "status": "error", "error": f"Lỗi kiểm tra QR Tuya: {e}"}

        if not success:
            code = str((info or {}).get("code") or "")
            msg = str((info or {}).get("msg") or "")
            # Ma cho quet QR cua Tuya (thuong chua xac nhan tren app)
            ml = msg.lower()
            if "expire" in ml or "invalid" in ml:
                return {"ok": False, "status": "expired", "error": "Mã QR đã hết hạn, vui lòng bấm Tạo mã QR mới."}
            return {"ok": True, "status": "pending", "code": code, "msg": msg or "Đang chờ bạn quét & xác nhận trên app Smart Life..."}

        # Thanh cong -> luu tuya_auth vao worker & persist
        t_ms = int(info.get("t") or int(time.time() * 1000))
        token_info = {
            "t": t_ms,
            "uid": str(info.get("uid") or ""),
            "expire_time": int(info.get("expire_time") or 7200),
            "access_token": str(info.get("access_token") or ""),
            "refresh_token": str(info.get("refresh_token") or ""),
        }
        tuya_auth = {
            "user_code": uc,
            "terminal_id": str(info.get("terminal_id") or ""),
            "endpoint": str(info.get("endpoint") or "https://apigw.iotbing.com"),
            "token_info": token_info,
            "aliases": (worker.tuya_auth or {}).get("aliases", {}) if isinstance(getattr(worker, "tuya_auth", None), dict) else {},
            "linked_at": time.time(),
            "device_names": [],
        }
        worker.tuya_auth = tuya_auth
        self.invalidate_tenant(tid)

        # Tai danh sach thiet bi ngay lap tuc
        devices_summary = []
        try:
            devices_summary = await self.list_devices_structured(tid, force_refresh=True)
            worker.tuya_auth["device_names"] = [d["name"] for d in devices_summary]
        except Exception as e:
            logger.warning("[%s] Linked Tuya OK nhung tai danh sach thiet bi bi loi: %s", worker.name, e)

        await self._persist_fn()
        return {
            "ok": True,
            "status": "linked",
            "devices": devices_summary,
        }

    def _build_manager(self, tid: str, worker: Any, loop: asyncio.AbstractEventLoop) -> Any:
        auth = getattr(worker, "tuya_auth", None)
        if not isinstance(auth, dict) or not auth.get("token_info"):
            return None

        def _on_token_refresh(new_tok: dict[str, Any]):
            if isinstance(worker.tuya_auth, dict):
                worker.tuya_auth["token_info"] = dict(new_tok)
                worker.tuya_auth["refreshed_at"] = time.time()
                logger.info("[%s] Tuya access_token refreshed & queued for persist", worker.name)
                try:
                    asyncio.run_coroutine_threadsafe(self._persist_fn(), loop)
                except Exception as e:
                    logger.warning("[%s] Failed scheduling persist after token refresh: %s", worker.name, e)

        listener = _TenantTokenListener(_on_token_refresh)
        return Manager(
            client_id=TUYA_CLIENT_ID,
            user_code=str(auth.get("user_code") or ""),
            terminal_id=str(auth.get("terminal_id") or ""),
            end_point=str(auth.get("endpoint") or "https://apigw.iotbing.com"),
            token_response=dict(auth.get("token_info") or {}),
            listener=listener,
        )

    async def _ensure_manager(self, tid: str, force_refresh: bool = False) -> tuple[Any, Any]:
        """Lay Manager cua tenant (co cache 60s de phan hoi giong noi cuc nhanh)."""
        if not TUYA_SDK_AVAILABLE:
            raise RuntimeError("Server chưa cài thư viện tuya-device-sharing-sdk.")
        worker = self._get_worker(tid)
        if worker is None:
            raise RuntimeError("Không xác định được robot hợp lệ.")
        auth = getattr(worker, "tuya_auth", None)
        if not isinstance(auth, dict) or not auth.get("token_info"):
            raise RuntimeError(
                f"Robot '{worker.name}' chưa liên kết nhà thông minh Tuya / Smart Life. "
                "Hãy vào trang Admin Render bấm nút '🏠 Nhà thông minh' trên thẻ robot này và quét mã QR bằng app Smart Life!"
            )

        loop = asyncio.get_running_loop()
        async with self._get_lock(tid):
            mgr = self._managers.get(tid)
            if mgr is None:
                mgr = self._build_manager(tid, worker, loop)
                self._managers[tid] = mgr
                self._last_sync[tid] = 0.0

            need_sync = force_refresh or (time.time() - self._last_sync.get(tid, 0.0) > 60.0) or not mgr.device_map
            if need_sync:
                def _sync():
                    mgr.update_device_cache()
                    try:
                        scenes = mgr.query_scenes()
                    except Exception:
                        scenes = []
                    return scenes

                scenes = await asyncio.to_thread(_sync)
                self._scenes_cache[tid] = scenes or []
                self._last_sync[tid] = time.time()
                # Cap nhat danh sach ten thiet bi luu trong metadata
                names = [str(getattr(d, "name", "")) for d in mgr.device_map.values() if getattr(d, "name", "")]
                if isinstance(worker.tuya_auth, dict) and worker.tuya_auth.get("device_names") != names:
                    worker.tuya_auth["device_names"] = names
                    asyncio.create_task(self._persist_fn())

            return worker, mgr

    async def list_devices_structured(self, tid: str, force_refresh: bool = True) -> list[dict[str, Any]]:
        worker, mgr = await self._ensure_manager(tid, force_refresh=force_refresh)
        aliases = (worker.tuya_auth or {}).get("aliases", {}) if isinstance(worker.tuya_auth, dict) else {}
        out: list[dict[str, Any]] = []
        for dev in mgr.device_map.values():
            dps = detect_switch_dps(dev)
            status_map = getattr(dev, "status", None) or {}
            is_on = any(status_map.get(dp) is True for dp in dps) if dps else None
            out.append({
                "id": str(getattr(dev, "id", "")),
                "name": str(getattr(dev, "name", "")),
                "alias": str(aliases.get(str(getattr(dev, "id", "")), "")),
                "category": str(getattr(dev, "category", "")),
                "product_name": str(getattr(dev, "product_name", "")),
                "online": bool(getattr(dev, "online", False)),
                "is_on": is_on,
                "switch_dps": dps,
                "state_text": format_device_state(dev),
            })
        out.sort(key=lambda x: normalize_vn(x["name"]))
        return out

    async def list_scenes_structured(self, tid: str) -> list[dict[str, Any]]:
        scenes = self._scenes_cache.get(tid) or []
        return [
            {
                "id": str(getattr(s, "scene_id", getattr(s, "id", ""))),
                "home_id": str(getattr(s, "home_id", "")),
                "name": str(getattr(s, "name", "")),
            }
            for s in scenes
        ]

    async def _send_device_commands(self, mgr: Any, device_id: str, commands: list[dict[str, Any]]) -> tuple[bool, str]:
        def _post():
            resp = mgr.customer_api.post(
                f"/v1.1/m/thing/{device_id}/commands",
                None,
                {"commands": commands},
            )
            return resp

        resp = await asyncio.to_thread(_post)
        if isinstance(resp, dict) and resp.get("success"):
            # Cap nhat nhanh trang thai trong cache local
            dev = mgr.device_map.get(device_id)
            if dev is not None and isinstance(getattr(dev, "status", None), dict):
                for cmd in commands:
                    dev.status[cmd["code"]] = cmd["value"]
            return True, "OK"
        msg = (resp or {}).get("msg", "Không rõ lỗi") if isinstance(resp, dict) else "Không nhận được phản hồi từ Tuya"
        return False, str(msg)

    async def execute_tool(self, args: dict[str, Any], session_id: str = "default") -> str:
        """Ham thuc thi chinh cho cong cu MCP `smart_home`."""
        action = normalize_vn(str(args.get("action") or "list"))
        device_query = str(args.get("device") or args.get("target") or "").strip()
        value = args.get("value")

        # Chuan hoa biet danh action tieng Viet/Anh
        if action in ("on", "bat", "mo", "turn on", "turn_on"):
            action = "turn_on"
        elif action in ("off", "tat", "dong", "turn off", "turn_off"):
            action = "turn_off"
        elif action in ("toggle", "dao", "chuyen"):
            action = "toggle"
        elif action in ("list", "devices", "danh sach", "xem danh sach"):
            action = "list"
        elif action in ("status", "check", "kiem tra", "trang thai"):
            action = "status"
        elif action in ("brightness", "set brightness", "set_brightness", "do sang"):
            action = "set_brightness"
        elif action in ("temp", "temperature", "set temp", "set_temp", "nhiet do"):
            action = "set_temp"
        elif action in ("scene", "run scene", "run_scene", "kich ban", "che do"):
            action = "run_scene"

        try:
            force = action in ("list", "status")
            worker, mgr = await self._ensure_manager(session_id, force_refresh=force)
        except Exception as e:
            err_s = str(e)
            if "1010" in err_s or "token" in err_s.lower() or "expire" in err_s.lower():
                self.invalidate_tenant(session_id)
                return f"Phiên đăng nhập Tuya/Smart Life đã hết hạn ({err_s}). Vui lòng mở trang Admin Render và quét lại mã QR Smart Life!"
            return err_s

        devices = list(mgr.device_map.values())
        scenes = self._scenes_cache.get(session_id) or []
        aliases = (worker.tuya_auth or {}).get("aliases", {}) if isinstance(worker.tuya_auth, dict) else {}

        # 1. LIET KE THIET BI & KICH BAN
        if action == "list":
            if not devices and not scenes:
                return "Tài khoản Smart Life đã kết nối nhưng chưa thấy thiết bị nào trong nhà."
            lines = [f"Danh sách {len(devices)} thiết bị nhà thông minh (Smart Life / Tuya):"]
            for idx, d in enumerate(devices, 1):
                al = aliases.get(str(d.id), "")
                al_txt = f" (biệt danh: {al})" if al else ""
                lines.append(f"{idx}. {d.name}{al_txt}: {format_device_state(d)}")
            if scenes:
                sc_names = ", ".join(str(getattr(s, "name", "")) for s in scenes[:10])
                lines.append(f"Kịch bản tự động (Smart): {sc_names}")
            return "\n".join(lines)

        # 2. CHAY KICH BAN (TAP-TO-RUN SCENE)
        if action == "run_scene":
            sc = match_scene(scenes, device_query)
            if sc is None:
                if not scenes:
                    return "Chưa có kịch bản (Tap-to-Run) nào trong mục Smart của app Smart Life."
                avail = ", ".join(str(getattr(s, "name", "")) for s in scenes[:8])
                return f"Không tìm thấy kịch bản '{device_query}'. Các kịch bản hiện có: {avail}."
            sc_id = str(getattr(sc, "scene_id", getattr(sc, "id", "")))
            try:
                await asyncio.to_thread(mgr.trigger_scene, str(sc.home_id), sc_id)
                return f"Đã kích hoạt kịch bản '{sc.name}' thành công!"
            except Exception as e:
                return f"Không kích hoạt được kịch bản '{sc.name}': {e}"

        # 3. KIEM TRA TRANG THAI
        if action == "status":
            if not device_query:
                return await self.execute_tool({"action": "list"}, session_id=session_id)
            matched = match_devices(devices, device_query, aliases)
            if not matched:
                avail = ", ".join(str(d.name) for d in devices[:8])
                return f"Không tìm thấy thiết bị '{device_query}'. Các thiết bị trong nhà: {avail}."
            parts = [f"{d.name}: {format_device_state(d)}" for d in matched]
            return " | ".join(parts)

        # 4. BAT / TAT / DAO / CHINH DO SANG / NHIET DO
        if not device_query:
            avail = ", ".join(str(d.name) for d in devices[:8])
            return f"Bạn muốn điều khiển thiết bị nào? Hiện có: {avail}."

        matched = match_devices(devices, device_query, aliases)
        if not matched:
            # Thu tim trong kich ban Smart neu nguoi dung noi "bat che do di ngu"
            sc = match_scene(scenes, device_query)
            if sc is not None and action in ("turn_on", "toggle"):
                sc_id = str(getattr(sc, "scene_id", getattr(sc, "id", "")))
                try:
                    await asyncio.to_thread(mgr.trigger_scene, str(sc.home_id), sc_id)
                    return f"Đã kích hoạt kịch bản '{sc.name}' thành công!"
                except Exception as e:
                    return f"Lỗi chạy kịch bản '{sc.name}': {e}"
            avail = ", ".join(str(d.name) for d in devices[:8])
            return f"Không tìm thấy thiết bị tên '{device_query}' trong nhà. Các thiết bị hiện có: {avail}."

        channel = extract_channel_number(device_query)

        if action in ("turn_on", "turn_off", "toggle"):
            results_ok: list[str] = []
            results_err: list[str] = []
            for dev in matched:
                if not getattr(dev, "online", False):
                    results_err.append(f"{dev.name} đang mất mạng/tắt nguồn vật lý")
                    continue
                dps = detect_switch_dps(dev, channel=channel)
                if not dps:
                    results_err.append(f"{dev.name} không có công tắc bật/tắt hỗ trợ")
                    continue
                status_map = getattr(dev, "status", None) or {}
                commands = []
                for dp in dps:
                    if action == "turn_on":
                        target_val = True
                    elif action == "turn_off":
                        target_val = False
                    else:
                        target_val = not bool(status_map.get(dp, False))
                    commands.append({"code": dp, "value": target_val})
                ok, err = await self._send_device_commands(mgr, str(dev.id), commands)
                if ok:
                    verb = "BẬT" if commands[0]["value"] else "TẮT"
                    ch_txt = f" (nút {channel})" if channel else ""
                    results_ok.append(f"{verb} {dev.name}{ch_txt}")
                else:
                    results_err.append(f"{dev.name} lỗi: {err}")

            if results_ok and not results_err:
                return "Đã " + ", ".join(results_ok) + " thành công!"
            if results_ok and results_err:
                return "Đã " + ", ".join(results_ok) + ". Lưu ý: " + "; ".join(results_err) + "."
            return "Không thể điều khiển: " + "; ".join(results_err) + "."

        if action == "set_brightness":
            try:
                pct = int(float(value)) if value is not None else 80
            except Exception:
                pct = 80
            pct = max(1, min(100, pct))
            dev = matched[0]
            b_dp, b_min, b_max = detect_brightness_dp(dev)
            if not b_dp:
                return f"Thiết bị '{dev.name}' không hỗ trợ chỉnh độ sáng (chỉ hỗ trợ bật/tắt)."
            scaled = int(round(b_min + (b_max - b_min) * (pct / 100.0)))
            cmds = [{"code": b_dp, "value": scaled}]
            # Dam bao den dang bat khi chinh do sang
            dps = detect_switch_dps(dev)
            if dps:
                cmds.insert(0, {"code": dps[0], "value": True})
            ok, err = await self._send_device_commands(mgr, str(dev.id), cmds)
            if ok:
                return f"Đã chỉnh độ sáng '{dev.name}' về mức {pct}%!"
            return f"Không chỉnh được độ sáng '{dev.name}': {err}"

        if action == "set_temp":
            try:
                temp_c = float(value) if value is not None else 26.0
            except Exception:
                temp_c = 26.0
            dev = matched[0]
            t_dp, t_min, t_max, scale = detect_temp_dp(dev)
            if not t_dp:
                return f"Thiết bị '{dev.name}' không hỗ trợ chỉnh nhiệt độ."
            raw_val = int(round(temp_c * (10 ** scale)))
            raw_val = max(t_min, min(t_max, raw_val))
            ok, err = await self._send_device_commands(mgr, str(dev.id), [{"code": t_dp, "value": raw_val}])
            if ok:
                return f"Đã đặt nhiệt độ '{dev.name}' về {temp_c:g}°C!"
            return f"Không chỉnh được nhiệt độ '{dev.name}': {err}"

        return f"Hành động '{action}' chưa được hỗ trợ cho thiết bị nhà thông minh."
