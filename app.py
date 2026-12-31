"""
XiaoZhi Vietnam Private Admin MCP Hub (27 Real-Time Tools - Owner Only + Self-Service Pending Queue)
- Bảo mật riêng tư tuyệt đối: Toàn bộ trang quản trị & API kích hoạt được khóa bằng mật khẩu Admin (chỉ chủ shop mới đăng nhập và duyệt/kích hoạt MCP Endpoint cho khách mua robot).
- Kho 27 công cụ MCP thực tế (Thời tiết, AQI, Vàng, Xăng, Tỷ giá, Quy đổi tiền, Lãi suất NH, Crypto, Fear & Greed, Chứng khoán VN/TG, Hàng hóa, Tài chính, Thời sự, Thể thao, Xổ số, Âm lịch, Biển số xe, Mã vùng, Tra số ĐT, Bách khoa, Google/Wiki Search, Thơ Việt Nam, Luyện nói Tiếng Anh, Kể chuyện cho bé, Dạy nấu ăn, 600 câu Lý thuyết Lái xe, Đố vui & Nối từ Tiếng Việt).
- Tách biệt hoàn toàn khỏi Web điều khiển QR nội bộ của Robot; đã gỡ bỏ hoàn toàn phần Shop trên Hub.
"""

import asyncio
import hashlib
import hmac
import json
import logging
import math
import os
import secrets
import time
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlparse

from aiohttp import web
import httpx
import websockets

from tools_vn import (
    build_mcp_tools_schema,
    execute_mcp_tool,
    register_pc_relay_handler,
    register_smart_home_handler,
)
from tuya_smart_home import TuyaSmartHomeHub

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("XiaoZhiMCPHub")

PORT = int(os.environ.get("PORT", "7860"))
DATA_DIR = Path(os.environ.get("DATA_DIR", "/data" if os.path.isdir("/data") and os.access("/data", os.W_OK) else "./data"))
DATA_DIR.mkdir(parents=True, exist_ok=True)
STORE_PATH = DATA_DIR / "tenants.json"
ADMIN_PATH = DATA_DIR / "admin.json"
PENDING_PATH = DATA_DIR / "pending.json"

MAX_PENDING_QUEUE = 200
PUBLIC_REG_RATE_LIMIT = 10
PUBLIC_REG_WINDOW_SEC = 60
MAX_ENDPOINT_LEN = 512
MAX_NAME_LEN = 120
MAX_NOTE_LEN = 300

GIST_TOKEN = os.environ.get("GITHUB_GIST_TOKEN", "").strip()
GIST_ID = os.environ.get("GITHUB_GIST_ID", "").strip()
DEFAULT_ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD", "admin8888").strip() or "admin8888"


class QueueFullError(Exception):
    pass


def tenant_id_from_endpoint(endpoint: str) -> str:
    return hashlib.sha256(endpoint.strip().encode("utf-8")).hexdigest()[:12]


def mask_endpoint(endpoint: str) -> str:
    if "token=" in endpoint:
        prefix, tok = endpoint.split("token=", 1)
        if len(tok) > 10:
            return f"{prefix}token={tok[:5]}...{tok[-4:]}"
    return endpoint[:28] + "..."


class TenantWorker:
    def __init__(self, hub: "McpHubManager", endpoint: str, meta: dict[str, Any]):
        self.hub = hub
        self.endpoint = endpoint.strip()
        self.tid = tenant_id_from_endpoint(self.endpoint)
        self.name: str = meta.get("name") or f"Khách-{self.tid[:6]}"
        self.note: str = meta.get("note") or ""
        self.created_at: float = meta.get("created_at") or time.time()
        raw_pc_tok = str(meta.get("pc_token") or "").strip()
        if raw_pc_tok:
            self.pc_token: str = raw_pc_tok
        elif len(hub.workers) == 0 and not meta.get("_is_new_tenant"):
            # Giu tuong thich cho robot chu shop da kich hoat truoc do
            self.pc_token = os.environ.get("PC_RELAY_DEFAULT_TOKEN", "kieninvent")
        else:
            self.pc_token = "pc_" + secrets.token_hex(6)

        self.connected: bool = False
        self.last_error: str = ""
        self.last_connected_at: float = 0.0
        self.tool_calls: int = int(meta.get("tool_calls") or 0)
        self.last_tool_name: str = ""
        raw_tuya = meta.get("tuya_auth")
        self.tuya_auth: dict[str, Any] | None = dict(raw_tuya) if isinstance(raw_tuya, dict) else None
        self._ws: Any = None
        self._task: asyncio.Task | None = None
        self._stop_event = asyncio.Event()

    def is_tuya_linked(self) -> bool:
        return isinstance(self.tuya_auth, dict) and bool(
            (self.tuya_auth.get("token_info") or {}).get("access_token")
        )

    def to_storage_dict(self) -> dict[str, Any]:
        data: dict[str, Any] = {
            "endpoint": self.endpoint,
            "name": self.name,
            "note": self.note,
            "pc_token": self.pc_token,
            "created_at": self.created_at,
            "tool_calls": self.tool_calls,
        }
        if self.is_tuya_linked():
            data["tuya_auth"] = self.tuya_auth
        return data

    def to_admin_dict(self) -> dict[str, Any]:
        tuya_ok = self.is_tuya_linked()
        tuya_devices = list((self.tuya_auth or {}).get("device_names") or []) if tuya_ok else []
        tuya_uc = str((self.tuya_auth or {}).get("user_code") or "") if tuya_ok else ""
        return {
            "id": self.tid,
            "name": self.name,
            "note": self.note,
            "pc_token": self.pc_token,
            "pc_online": pc_relay.is_online(self.pc_token),
            "tuya_linked": tuya_ok,
            "tuya_user_code": tuya_uc,
            "tuya_devices": tuya_devices,
            "endpoint": self.endpoint,
            "masked_endpoint": mask_endpoint(self.endpoint),
            "connected": self.connected,
            "tool_calls": self.tool_calls,
            "last_tool_name": self.last_tool_name,
            "last_error": self.last_error,
            "created_at": self.created_at,
        }

    def start(self, delay_sec: float = 0.0):
        if self._task is None or self._task.done():
            self._stop_event.clear()
            self._task = asyncio.create_task(self._run_loop(delay_sec=delay_sec), name=f"mcp-{self.tid}")

    async def stop(self):
        self._stop_event.set()
        if self._ws is not None:
            try:
                await self._ws.close()
            except Exception:
                pass
        if self._task and not self._task.done():
            self._task.cancel()
            try:
                await self._task
            except (asyncio.CancelledError, Exception):
                pass

    async def _handle_jsonrpc(self, raw_msg: str) -> str | None:
        try:
            req = json.loads(raw_msg)
        except Exception:
            return None

        method = req.get("method", "")
        msg_id = req.get("id")
        params = req.get("params") or {}

        if msg_id is None:
            return None

        if method == "initialize":
            client_proto = params.get("protocolVersion") or "2024-11-05"
            res = {
                "protocolVersion": client_proto,
                "capabilities": {"tools": {"listChanged": True}},
                "serverInfo": {"name": "xiaozhi-vn-mcp-hub", "version": "3.0.0"},
            }
            return json.dumps({"jsonrpc": "2.0", "id": msg_id, "result": res}, ensure_ascii=False)

        if method == "ping":
            return json.dumps({"jsonrpc": "2.0", "id": msg_id, "result": {}}, ensure_ascii=False)

        if method == "tools/list":
            tools = build_mcp_tools_schema()
            return json.dumps({"jsonrpc": "2.0", "id": msg_id, "result": {"tools": tools}}, ensure_ascii=False)

        if method == "tools/call":
            t_name = params.get("name", "")
            t_args = params.get("arguments") or {}
            self.tool_calls += 1
            self.last_tool_name = t_name
            logger.info("[%s | %s] Calling tool '%s' args=%s", self.name, self.tid[:6], t_name, t_args)
            try:
                output_text = await execute_mcp_tool(t_name, t_args, session_id=self.tid)
                return json.dumps(
                    {
                        "jsonrpc": "2.0",
                        "id": msg_id,
                        "result": {
                            "content": [{"type": "text", "text": output_text}],
                            "isError": False,
                        },
                    },
                    ensure_ascii=False,
                )
            except Exception as e:
                logger.warning("[%s] Tool '%s' error: %s", self.name, t_name, e)
                return json.dumps(
                    {
                        "jsonrpc": "2.0",
                        "id": msg_id,
                        "result": {
                            "content": [{"type": "text", "text": f"Lỗi khi tra cứu {t_name}: {e}"}],
                            "isError": True,
                        },
                    },
                    ensure_ascii=False,
                )

        if method in ("resources/list", "resources/templates/list"):
            return json.dumps({"jsonrpc": "2.0", "id": msg_id, "result": {"resources": []}}, ensure_ascii=False)
        if method == "prompts/list":
            return json.dumps({"jsonrpc": "2.0", "id": msg_id, "result": {"prompts": []}}, ensure_ascii=False)

        return json.dumps(
            {
                "jsonrpc": "2.0",
                "id": msg_id,
                "error": {"code": -32601, "message": f"Method not found: {method}"},
            },
            ensure_ascii=False,
        )

    async def _run_loop(self, delay_sec: float = 0.0):
        if delay_sec > 0:
            try:
                await asyncio.wait_for(self._stop_event.wait(), timeout=delay_sec)
                return
            except asyncio.TimeoutError:
                pass
        backoff = 2
        while not self._stop_event.is_set():
            try:
                logger.info("[%s] Connecting to xiaozhi.me MCP endpoint (%s)...", self.name, mask_endpoint(self.endpoint))
                async with websockets.connect(
                    self.endpoint,
                    ping_interval=25,
                    ping_timeout=20,
                    close_timeout=5,
                    max_size=2 * 1024 * 1024,
                ) as ws:
                    self._ws = ws
                    self.connected = True
                    self.last_error = ""
                    self.last_connected_at = time.time()
                    backoff = 2
                    logger.info(
                        "[%s] Connected LIVE to xiaozhi.me MCP (%d tools active)!",
                        self.name,
                        len(build_mcp_tools_schema()),
                    )

                    async for raw in ws:
                        if isinstance(raw, bytes):
                            raw = raw.decode("utf-8", "ignore")
                        asyncio.create_task(self._dispatch_and_reply(ws, raw))

            except asyncio.CancelledError:
                break
            except Exception as e:
                self.last_error = str(e)[:120]
                logger.warning("[%s] Disconnected (%s). Reconnecting in %ds...", self.name, self.last_error, backoff)
            finally:
                self.connected = False
                self._ws = None

            try:
                await asyncio.wait_for(self._stop_event.wait(), timeout=backoff)
            except asyncio.TimeoutError:
                pass
            backoff = min(backoff * 2, 60)

    async def _dispatch_and_reply(self, ws: Any, raw: str):
        resp = await self._handle_jsonrpc(raw)
        if resp and self.connected:
            try:
                await ws.send(resp)
            except Exception as e:
                logger.debug("[%s] Send failed: %s", self.name, e)


class McpHubManager:
    def __init__(self):
        self.workers: dict[str, TenantWorker] = {}
        self.pending: dict[str, dict[str, Any]] = {}
        self._reg_rate: dict[str, list[float]] = {}
        self.started_at = time.time()
        self._save_lock = asyncio.Lock()
        self.admin_password: str = DEFAULT_ADMIN_PASSWORD
        self.token_secret: str = secrets.token_hex(32)
        self.gist_sync_error: str = ""

    def make_auth_token(self) -> str:
        sig = hmac.new(
            self.token_secret.encode("utf-8"),
            f"admin:{self.admin_password}".encode("utf-8"),
            hashlib.sha256,
        ).hexdigest()
        return sig

    def verify_auth_token(self, token: str) -> bool:
        if not token:
            return False
        expected = self.make_auth_token()
        return hmac.compare_digest(token.strip(), expected)

    def verify_password(self, pwd: str) -> bool:
        return bool(pwd) and hmac.compare_digest(pwd.strip(), self.admin_password)

    async def initialize(self):
        records: list[dict[str, Any]] = []
        pending_records: list[dict[str, Any]] = []

        # Load local admin config if saved
        if ADMIN_PATH.exists():
            try:
                adm = json.loads(ADMIN_PATH.read_text(encoding="utf-8"))
                if adm.get("admin_password") and not os.environ.get("ADMIN_PASSWORD"):
                    self.admin_password = adm["admin_password"]
                if adm.get("token_secret"):
                    self.token_secret = adm["token_secret"]
            except Exception:
                pass

        # 1. Restore from GitHub Gist if configured
        if GIST_TOKEN and GIST_ID:
            try:
                async with httpx.AsyncClient(timeout=8.0) as client:
                    r = await client.get(
                        f"https://api.github.com/gists/{GIST_ID}",
                        headers={"Authorization": f"Bearer {GIST_TOKEN}", "Accept": "application/vnd.github+json"},
                    )
                    if r.status_code == 200:
                        files = (r.json() or {}).get("files") or {}
                        if "tenants.json" in files and files["tenants.json"].get("content"):
                            try:
                                loaded_t = json.loads(files["tenants.json"]["content"])
                                if isinstance(loaded_t, list):
                                    records = loaded_t
                                    logger.info("Restored %d customer devices from GitHub Gist", len(records))
                            except Exception as e:
                                logger.warning("Gist tenants.json parse warning: %s", e)
                        if "pending.json" in files and files["pending.json"].get("content"):
                            try:
                                loaded_p = json.loads(files["pending.json"]["content"])
                                if isinstance(loaded_p, list):
                                    pending_records = loaded_p
                                    logger.info("Restored %d pending requests from GitHub Gist", len(pending_records))
                            except Exception as e:
                                logger.warning("Gist pending.json parse warning: %s", e)
                        if "admin.json" in files and files["admin.json"].get("content"):
                            try:
                                adm_g = json.loads(files["admin.json"]["content"])
                                if isinstance(adm_g, dict):
                                    if adm_g.get("admin_password") and not os.environ.get("ADMIN_PASSWORD"):
                                        self.admin_password = adm_g["admin_password"]
                                    if adm_g.get("token_secret"):
                                        self.token_secret = adm_g["token_secret"]
                            except Exception as e:
                                logger.warning("Gist admin.json parse warning: %s", e)
                        self.gist_sync_error = ""
                    else:
                        self.gist_sync_error = f"HTTP {r.status_code}"
                        logger.warning("GitHub Gist restore HTTP %d: %s", r.status_code, r.text[:160])
            except Exception as e:
                self.gist_sync_error = str(e)[:80]
                logger.warning("GitHub Gist restore skipped: %s", e)

        # 2. Fallback to local disk JSON
        if not records and STORE_PATH.exists():
            try:
                loaded_t = json.loads(STORE_PATH.read_text(encoding="utf-8"))
                if isinstance(loaded_t, list):
                    records = loaded_t
                logger.info("Loaded %d customer devices from %s", len(records), STORE_PATH)
            except Exception as e:
                logger.warning("Local store load error: %s", e)

        if not pending_records and PENDING_PATH.exists():
            try:
                loaded_p = json.loads(PENDING_PATH.read_text(encoding="utf-8"))
                if isinstance(loaded_p, list):
                    pending_records = loaded_p
                logger.info("Loaded %d pending requests from %s", len(pending_records), PENDING_PATH)
            except Exception as e:
                logger.warning("Local pending load error: %s", e)

        for idx, item in enumerate(records):
            if not isinstance(item, dict):
                continue
            ep = (item.get("endpoint") or "").strip()
            if ep.startswith("ws://") or ep.startswith("wss://"):
                w = TenantWorker(self, ep, item)
                self.workers[w.tid] = w
                # Stagger startup slightly when managing many devices (avoid connection spike)
                w.start(delay_sec=min(idx * 0.05, 10.0))

        # Restore pending queue WITHOUT constructing or starting TenantWorker
        for item in pending_records:
            if not isinstance(item, dict):
                continue
            try:
                raw_ep = item.get("endpoint")
                if not isinstance(raw_ep, str):
                    continue
                ep = raw_ep.strip()
                if not ep or len(ep) > MAX_ENDPOINT_LEN or any(ch.isspace() for ch in ep):
                    continue
                parsed = urlparse(ep)
                if parsed.scheme.lower() not in ("ws", "wss") or not parsed.netloc or not parsed.hostname:
                    continue
                tid = tenant_id_from_endpoint(ep)
                if tid in self.workers:
                    continue
                raw_name = item.get("name")
                name_val = str(raw_name).strip() if raw_name is not None else ""
                if not name_val:
                    name_val = f"Khách-{tid[:6]}"
                raw_note = item.get("note")
                note_val = str(raw_note).strip() if raw_note is not None else ""
                raw_ts = item.get("submitted_at")
                try:
                    submitted_at = float(raw_ts) if raw_ts is not None and not isinstance(raw_ts, bool) else time.time()
                    if not math.isfinite(submitted_at):
                        submitted_at = time.time()
                except (TypeError, ValueError):
                    submitted_at = time.time()
                self.pending[tid] = {
                    "id": tid,
                    "endpoint": ep,
                    "name": name_val,
                    "note": note_val,
                    "submitted_at": submitted_at,
                }
            except Exception as e:
                logger.warning("Skipping corrupt pending record during initialize: %s", e)

        # 3. Auto-register DEFAULT_MCP_ENDPOINTS from environment variable
        env_eps = os.environ.get("DEFAULT_MCP_ENDPOINTS", "") or os.environ.get("MCP_ENDPOINT", "")
        for idx, raw_ep in enumerate(env_eps.split(",")):
            ep = raw_ep.strip()
            if ep.startswith("ws://") or ep.startswith("wss://"):
                tid = tenant_id_from_endpoint(ep)
                self.pending.pop(tid, None)
                if tid not in self.workers:
                    w = TenantWorker(self, ep, {"name": f"Robot-Mặc-Định-{idx + 1}"})
                    self.workers[tid] = w
                    w.start()

        await self.save_admin()
        if self.workers or self.pending:
            await self._persist_state(save_tenants=bool(self.workers), save_pending=bool(self.pending))

    async def save_admin(self):
        txt = json.dumps({"admin_password": self.admin_password, "token_secret": self.token_secret}, ensure_ascii=False, indent=2)
        ADMIN_PATH.write_text(txt, encoding="utf-8")
        if GIST_TOKEN and GIST_ID:
            asyncio.create_task(self._sync_to_gist({"admin.json": {"content": txt}}))

    async def _persist_state(self, save_tenants: bool = False, save_pending: bool = False):
        async with self._save_lock:
            files_dict: dict[str, Any] = {}
            if save_tenants:
                t_payload = [w.to_storage_dict() for w in self.workers.values()]
                t_txt = json.dumps(t_payload, ensure_ascii=False, indent=2)
                STORE_PATH.write_text(t_txt, encoding="utf-8")
                files_dict["tenants.json"] = {"content": t_txt}
            if save_pending:
                p_payload = list(self.pending.values())
                p_txt = json.dumps(p_payload, ensure_ascii=False, indent=2)
                PENDING_PATH.write_text(p_txt, encoding="utf-8")
                files_dict["pending.json"] = {"content": p_txt}
            if files_dict and GIST_TOKEN and GIST_ID:
                await self._sync_to_gist(files_dict)

    async def save(self):
        await self._persist_state(save_tenants=True)

    async def save_pending(self):
        await self._persist_state(save_pending=True)

    async def _sync_to_gist(self, files_dict: dict[str, Any]):
        try:
            async with httpx.AsyncClient(timeout=8.0) as client:
                for attempt in range(3):
                    r = await client.patch(
                        f"https://api.github.com/gists/{GIST_ID}",
                        headers={"Authorization": f"Bearer {GIST_TOKEN}", "Accept": "application/vnd.github+json"},
                        json={"files": files_dict},
                    )
                    if r.status_code == 200:
                        self.gist_sync_error = ""
                        return
                    if r.status_code == 409 and attempt < 2:
                        await asyncio.sleep(0.8 * (attempt + 1))
                        continue
                    self.gist_sync_error = f"HTTP {r.status_code}"
                    logger.warning("GitHub Gist sync HTTP %d: %s", r.status_code, r.text[:160])
                    return
        except Exception as e:
            self.gist_sync_error = str(e)[:80]
            logger.warning("GitHub Gist sync warning: %s", e)

    def _activate_worker_no_save(self, endpoint: str, name: str, note: str = "") -> TenantWorker:
        ep = endpoint.strip()
        if not (ep.startswith("wss://") or ep.startswith("ws://")):
            raise ValueError("MCP Endpoint phải bắt đầu bằng wss:// hoặc ws:// (copy từ xiaozhi.me)")
        tid = tenant_id_from_endpoint(ep)
        existing = self.workers.get(tid)
        if existing:
            if name.strip():
                existing.name = name.strip()
            if note.strip():
                existing.note = note.strip()
            existing.start()
            return existing

        w = TenantWorker(
            self,
            ep,
            {"name": name.strip() or f"Khách-{tid[:6]}", "note": note.strip(), "_is_new_tenant": True},
        )
        self.workers[tid] = w
        w.start()
        return w

    async def upsert_device(self, endpoint: str, name: str, note: str = "") -> TenantWorker:
        w = self._activate_worker_no_save(endpoint, name, note)
        was_pending = self.pending.pop(w.tid, None) is not None
        await self._persist_state(save_tenants=True, save_pending=was_pending)
        return w

    async def remove_device_by_id_or_ep(self, target: str) -> bool:
        t = target.strip()
        tid = t if t in self.workers else tenant_id_from_endpoint(t)
        w = self.workers.pop(tid, None)
        if not w:
            return False
        await w.stop()
        await self.save()
        return True

    def check_public_rate_limit(self, client_ip: str) -> bool:
        now = time.time()
        cutoff = now - PUBLIC_REG_WINDOW_SEC
        if len(self._reg_rate) > 2000:
            stale = [ip for ip, ts_list in self._reg_rate.items() if not ts_list or ts_list[-1] < cutoff]
            for ip in stale:
                self._reg_rate.pop(ip, None)
        hist = [ts for ts in self._reg_rate.get(client_ip, []) if ts >= cutoff]
        if len(hist) >= PUBLIC_REG_RATE_LIMIT:
            self._reg_rate[client_ip] = hist
            return False
        hist.append(now)
        self._reg_rate[client_ip] = hist
        return True

    async def submit_pending(self, endpoint: str, name: str, note: str = "") -> tuple[str, str]:
        ep = endpoint.strip()
        tid = tenant_id_from_endpoint(ep)
        if tid in self.workers:
            return "already_active", tid
        if tid not in self.pending:
            if len(self.pending) >= MAX_PENDING_QUEUE:
                raise QueueFullError("Hàng đợi chờ duyệt hiện đã đầy, vui lòng liên hệ trực tiếp chủ shop.")
            self.pending[tid] = {
                "id": tid,
                "endpoint": ep,
                "name": name.strip(),
                "note": note.strip(),
                "submitted_at": time.time(),
            }
            await self.save_pending()
        return "pending", tid

    async def approve_pending(
        self, tid: str, name_override: str | None = None, note_override: str | None = None
    ) -> TenantWorker | None:
        item = self.pending.pop(tid, None)
        if not item:
            return None
        final_name = name_override.strip() if (name_override and name_override.strip()) else item["name"]
        final_note = note_override.strip() if (note_override is not None and note_override.strip()) else item.get("note", "")
        w = self._activate_worker_no_save(item["endpoint"], final_name, final_note)
        await self._persist_state(save_tenants=True, save_pending=True)
        return w

    async def reject_pending(self, tid: str) -> bool:
        item = self.pending.pop(tid, None)
        if not item:
            return False
        await self.save_pending()
        return True


hub = McpHubManager()
STATIC_DIR = Path(__file__).parent / "static"


def _require_admin(request: web.Request) -> None:
    auth = request.headers.get("Authorization", "")
    token = auth[7:].strip() if auth.lower().startswith("bearer ") else ""
    if not hub.verify_auth_token(token):
        raise web.HTTPUnauthorized(
            text=json.dumps({"ok": False, "error": "Chưa đăng nhập quyền Quản trị Admin."}, ensure_ascii=False),
            content_type="application/json",
        )


def _get_client_ip(request: web.Request) -> str:
    xff = (request.headers.get("X-Forwarded-For") or "").strip()
    if xff:
        first = xff.split(",")[0].strip()
        if first:
            return first
    return request.remote or "unknown"


def _validate_public_registration(body: Any) -> tuple[str, str, str]:
    if not isinstance(body, dict):
        raise ValueError("Dữ liệu JSON không hợp lệ.")
    endpoint = str(body.get("endpoint") or "").strip()
    name = str(body.get("name") or "").strip()
    note = str(body.get("note") or "").strip()

    if not endpoint:
        raise ValueError("Vui lòng nhập URL Điểm cuối MCP (wss://api.xiaozhi.me/mcp/?token=...).")
    if len(endpoint) > MAX_ENDPOINT_LEN:
        raise ValueError(f"URL Điểm cuối MCP quá dài (tối đa {MAX_ENDPOINT_LEN} ký tự).")
    if any(ch.isspace() for ch in endpoint):
        raise ValueError("URL Điểm cuối MCP không được chứa khoảng trắng.")

    parsed = urlparse(endpoint)
    if parsed.scheme.lower() not in ("ws", "wss") or not parsed.netloc or not parsed.hostname:
        raise ValueError("URL Điểm cuối MCP phải bắt đầu bằng wss:// hoặc ws:// và có tên miền hợp lệ.")

    host_low = parsed.hostname.lower()
    if host_low == "xiaozhi.me" or host_low.endswith(".xiaozhi.me"):
        qs = parse_qs(parsed.query)
        tokens = [t.strip() for t in qs.get("token", []) if t and t.strip()]
        if not tokens:
            raise ValueError("Link MCP của xiaozhi.me bắt buộc phải có tham số token= hợp lệ.")

    if not name:
        raise ValueError("Vui lòng nhập Tên khách hàng hoặc Tên Robot.")
    if len(name) > MAX_NAME_LEN:
        raise ValueError(f"Tên thiết bị / khách hàng quá dài (tối đa {MAX_NAME_LEN} ký tự).")
    if len(note) > MAX_NOTE_LEN:
        raise ValueError(f"Ghi chú quá dài (tối đa {MAX_NOTE_LEN} ký tự).")

    return endpoint, name, note


async def handle_index(request: web.Request) -> web.Response:
    html_file = STATIC_DIR / "index.html"
    if not html_file.exists():
        html_file = Path(__file__).parent / "index.html"
    return web.FileResponse(html_file)


async def handle_health(request: web.Request) -> web.Response:
    # Public keep-alive endpoint — exposes NO device or tenant secrets
    return web.json_response({
        "ok": True,
        "service": "XiaoZhi Private MCP Hub",
        "tools_count": len(build_mcp_tools_schema()),
        "pc_agents_online": pc_relay.connected_count(),
    })


async def handle_public_status(request: web.Request) -> web.Response:
    # Public safe aggregate status — strictly NO devices, pending_devices, endpoint, name, note, or last_error
    tools = [{"name": t["name"], "description": t["description"]} for t in build_mcp_tools_schema()]
    return web.json_response(
        {
            "ok": True,
            "status": "online",
            "service": "XiaoZhi VN MCP Hub",
            "online_devices": sum(1 for w in hub.workers.values() if w.connected),
            "total_devices": len(hub.workers),
            "tools_count": len(tools),
            "uptime_sec": int(time.time() - hub.started_at),
            "tools": tools,
        }
    )


async def handle_public_register(request: web.Request) -> web.Response:
    client_ip = _get_client_ip(request)
    if not hub.check_public_rate_limit(client_ip):
        return web.json_response(
            {"ok": False, "error": "Bạn gửi yêu cầu quá nhanh. Vui lòng thử lại sau 1 phút."},
            status=429,
        )

    try:
        body = await request.json()
    except Exception:
        return web.json_response({"ok": False, "error": "Payload JSON không hợp lệ."}, status=400)

    try:
        endpoint, name, note = _validate_public_registration(body)
        status_str, tid = await hub.submit_pending(endpoint, name, note)
    except ValueError as e:
        return web.json_response({"ok": False, "error": str(e)}, status=400)
    except QueueFullError as e:
        return web.json_response({"ok": False, "error": str(e)}, status=429)

    if status_str == "already_active":
        return web.json_response(
            {
                "ok": True,
                "status": "already_active",
                "message": "Thiết bị này đã được kích hoạt trước đó.",
            }
        )

    return web.json_response(
        {
            "ok": True,
            "status": "pending",
            "request_id": tid,
            "message": "Đã gửi yêu cầu kích hoạt. Vui lòng chờ chủ shop xác nhận duyệt.",
        }
    )


async def handle_login(request: web.Request) -> web.Response:
    try:
        body = await request.json()
        pwd = (body.get("password") or "").strip()
        if not hub.verify_password(pwd):
            return web.json_response({"ok": False, "error": "Mật khẩu Admin không chính xác!"}, status=401)
        return web.json_response({"ok": True, "token": hub.make_auth_token()})
    except Exception as e:
        return web.json_response({"ok": False, "error": str(e)}, status=400)


async def handle_change_password(request: web.Request) -> web.Response:
    _require_admin(request)
    try:
        body = await request.json()
    except Exception:
        return web.json_response({"ok": False, "error": "Payload JSON không hợp lệ."}, status=400)
    new_pwd = (body.get("new_password") or "").strip()
    if len(new_pwd) < 4:
        return web.json_response({"ok": False, "error": "Mật khẩu mới phải từ 4 ký tự trở lên."}, status=400)
    hub.admin_password = new_pwd
    await hub.save_admin()
    return web.json_response({"ok": True, "token": hub.make_auth_token()})


async def handle_status(request: web.Request) -> web.Response:
    _require_admin(request)
    devices = [w.to_admin_dict() for w in hub.workers.values()]
    devices.sort(key=lambda d: d["created_at"], reverse=True)
    pending_devices = [
        {
            "id": p["id"],
            "name": p["name"],
            "note": p.get("note", ""),
            "masked_endpoint": mask_endpoint(p["endpoint"]),
            "endpoint": p["endpoint"],
            "submitted_at": p["submitted_at"],
        }
        for p in hub.pending.values()
    ]
    pending_devices.sort(key=lambda d: d["submitted_at"], reverse=True)
    online_count = sum(1 for d in devices if d["connected"])
    total_calls = sum(d["tool_calls"] for d in devices)
    tools = [{"name": t["name"], "description": t["description"]} for t in build_mcp_tools_schema()]
    return web.json_response(
        {
            "ok": True,
            "service": "XiaoZhi Private Admin MCP Hub",
            "uptime_sec": int(time.time() - hub.started_at),
            "total_devices": len(devices),
            "online_devices": online_count,
            "total_tool_calls": total_calls,
            "tools_count": len(tools),
            "pending_count": len(pending_devices),
            "pending_devices": pending_devices,
            "gist_backup_enabled": bool(GIST_TOKEN and GIST_ID),
            "gist_sync_error": hub.gist_sync_error,
            "tools": tools,
            "devices": devices,
        }
    )


async def handle_register_device(request: web.Request) -> web.Response:
    _require_admin(request)
    try:
        body = await request.json()
        ep = (body.get("endpoint") or "").strip()
        name = (body.get("name") or "").strip()
        note = (body.get("note") or "").strip()
        w = await hub.upsert_device(ep, name, note)
        await asyncio.sleep(0.9)
        return web.json_response({"ok": True, "device": w.to_admin_dict()})
    except Exception as e:
        return web.json_response({"ok": False, "error": str(e)}, status=400)


async def handle_approve_pending(request: web.Request) -> web.Response:
    _require_admin(request)
    try:
        body = await request.json()
    except Exception:
        return web.json_response({"ok": False, "error": "Payload JSON không hợp lệ."}, status=400)
    tid = str((body.get("id") or "") if isinstance(body, dict) else "").strip()
    if not tid:
        return web.json_response({"ok": False, "error": "Thiếu mã yêu cầu chờ duyệt (id)."}, status=400)
    name_ov = str(body.get("name")) if body.get("name") is not None else None
    note_ov = str(body.get("note")) if body.get("note") is not None else None
    w = await hub.approve_pending(tid, name_ov, note_ov)
    if not w:
        return web.json_response({"ok": False, "error": "Không tìm thấy yêu cầu chờ duyệt."}, status=404)
    await asyncio.sleep(0.9)
    return web.json_response({"ok": True, "device": w.to_admin_dict()})


async def handle_reject_pending(request: web.Request) -> web.Response:
    _require_admin(request)
    try:
        body = await request.json()
    except Exception:
        return web.json_response({"ok": False, "error": "Payload JSON không hợp lệ."}, status=400)
    tid = str((body.get("id") or "") if isinstance(body, dict) else "").strip()
    if not tid:
        return web.json_response({"ok": False, "error": "Thiếu mã yêu cầu chờ duyệt (id)."}, status=400)
    removed = await hub.reject_pending(tid)
    if not removed:
        return web.json_response({"ok": False, "error": "Không tìm thấy yêu cầu chờ duyệt."}, status=404)
    return web.json_response({"ok": True})


async def handle_delete_device(request: web.Request) -> web.Response:
    _require_admin(request)
    try:
        body = await request.json()
    except Exception:
        return web.json_response({"ok": False, "error": "Payload JSON không hợp lệ."}, status=400)
    target = (body.get("id") or body.get("endpoint") or "").strip()
    removed = await hub.remove_device_by_id_or_ep(target)
    if not removed:
        return web.json_response({"ok": False, "error": "Không tìm thấy thiết bị cần xóa."}, status=404)
    return web.json_response({"ok": True})


async def handle_test_tool(request: web.Request) -> web.Response:
    _require_admin(request)
    try:
        body = await request.json()
        tool_name = body.get("tool") or "gold_price"
        args = body.get("arguments") or {}
        sid = str(body.get("session_id") or "").strip()
        if not sid and tool_name == "smart_home":
            for w in hub.workers.values():
                if w.is_tuya_linked():
                    sid = w.tid
                    break
        out = await execute_mcp_tool(tool_name, args, session_id=sid or "default")
        return web.json_response({"ok": True, "tool": tool_name, "output": out})
    except Exception as e:
        return web.json_response({"ok": False, "error": str(e)}, status=400)


class PcRelayManager:
    """Quan ly ket noi WebSocket tu PC Agent voi cach ly ma bao mat rieng (pc_token) cho tung khach hang."""

    def __init__(self) -> None:
        self._agents: dict[str, web.WebSocketResponse] = {}
        self._pending: dict[str, asyncio.Future] = {}

    def connected_count(self) -> int:
        return sum(1 for ws in self._agents.values() if not ws.closed)

    def is_online(self, pc_token: str) -> bool:
        ws = self._agents.get(pc_token)
        return ws is not None and not ws.closed

    def _find_owner_by_token(self, token: str) -> "TenantWorker | None":
        for w in hub.workers.values():
            if w.pc_token == token:
                return w
        return None

    async def disconnect_token(self, token: str) -> None:
        ws = self._agents.pop(token, None)
        if ws is not None and not ws.closed:
            try:
                await ws.close()
            except Exception:
                pass

    async def handle_ws(self, request: web.Request) -> web.WebSocketResponse:
        token = (request.query.get("token") or request.headers.get("X-Token") or "").strip()
        if len(token) < 4 or len(token) > 64:
            return web.json_response({"ok": False, "error": "Thiếu token hợp lệ."}, status=401)

        # Chi cho phep PC co pc_token khop voi 1 robot da duoc duyet (hoac trong moi truong unit test chua co worker)
        if hub.workers and self._find_owner_by_token(token) is None:
            logger.warning("[PC-RELAY] Tu choi ket noi PC voi token khong hop le (%s...)", token[:4])
            return web.json_response({"ok": False, "error": "Mã bảo mật pc_token không hợp lệ hoặc chưa được duyệt."}, status=403)

        # Tat heartbeat control-frame (hay bi proxy Cloudflare/Render ngat oan sau 40-60s),
        # dung JSON ping/pong tang ung dung + autoping=True de giu ket noi 24/7!
        ws = web.WebSocketResponse(heartbeat=None, autoping=True, max_msg_size=4 * 1024 * 1024)
        await ws.prepare(request)

        old = self._agents.get(token)
        if old is not None and not old.closed:
            try:
                await old.close()
            except Exception:
                pass
        self._agents[token] = ws
        owner = self._find_owner_by_token(token)
        owner_label = owner.name if owner else "test"
        logger.info("[PC-RELAY] PC Agent connected (owner=%s, token=%s..., total=%d)", owner_label, token[:4], self.connected_count())

        async def _server_keepalive() -> None:
            try:
                while not ws.closed:
                    await asyncio.sleep(25.0)
                    if ws.closed:
                        break
                    await ws.send_json({"type": "server_ping", "ts": time.time()})
            except Exception:
                pass

        ka_task = asyncio.create_task(_server_keepalive())
        try:
            async for msg in ws:
                if msg.type == web.WSMsgType.TEXT:
                    try:
                        data = json.loads(msg.data)
                    except Exception:
                        continue
                    mtype = data.get("type")
                    if mtype == "ping":
                        await ws.send_json({"type": "pong", "ts": time.time()})
                        continue
                    if mtype == "pong":
                        continue
                    req_id = str(data.get("req_id") or "")
                    fut = self._pending.pop(req_id, None)
                    if fut is not None and not fut.done():
                        fut.set_result(str(data.get("result") or "Đã thực thi lệnh trên máy tính."))
                elif msg.type == web.WSMsgType.ERROR:
                    logger.warning("[PC-RELAY] WS error (owner=%s): %s", owner_label, ws.exception())
                    break
        finally:
            ka_task.cancel()
            if self._agents.get(token) is ws:
                self._agents.pop(token, None)
            logger.info("[PC-RELAY] PC Agent disconnected (owner=%s, code=%s, total=%d)", owner_label, ws.close_code, self.connected_count())
        return ws

    async def execute_command(self, args: dict[str, Any], session_id: str = "default", timeout: float = 35.0) -> str:
        worker = hub.workers.get(session_id)
        if worker is not None:
            target_tok = worker.pc_token
        elif not hub.workers:
            # Chi dung cho unit test khi hub.workers rong
            target_tok = os.environ.get("PC_RELAY_DEFAULT_TOKEN", "kieninvent")
        else:
            return "Không xác định được thiết bị robot hợp lệ để định tuyến tới máy tính."

        # CACH LY TUYET DOI: Chi gui dung toi PC dang dung pc_token cua chinh robot nay.
        # Cho toi da 4.0s phong truong hop PC Agent dang tu noi lai (1.2s) giua 2 lenh!
        ws = self._agents.get(target_tok)
        if ws is None or ws.closed:
            grace_end = time.time() + 4.0
            while time.time() < grace_end:
                await asyncio.sleep(0.15)
                ws = self._agents.get(target_tok)
                if ws is not None and not ws.closed:
                    break

        if ws is None or ws.closed:
            w_name = worker.name if worker is not None else session_id[:6]
            tok_hint = (target_tok[:4] + "***") if len(target_tok) > 4 else target_tok
            logger.warning(
                "[PC-RELAY] MISS worker=%s tid=%s target_tok=%s online_count=%d",
                w_name,
                session_id[:6],
                tok_hint,
                self.connected_count(),
            )
            return (
                f"Máy tính của thiết bị '{w_name}' (mã {tok_hint}) hiện chưa kết nối tới Cloud Relay. "
                "Hãy kiểm tra trên trang Admin Render xem thiết bị này có bị trùng kết nối hoặc khác mã pc_token với pc_agent_config.json không."
            )

        req_id = secrets.token_hex(8)
        loop = asyncio.get_running_loop()
        fut: asyncio.Future = loop.create_future()
        self._pending[req_id] = fut
        try:
            await ws.send_json({"req_id": req_id, "payload": args})
            return await asyncio.wait_for(fut, timeout=timeout)
        except asyncio.TimeoutError:
            self._pending.pop(req_id, None)
            return "Lệnh gửi tới máy tính quá thời gian chờ (35 giây)."
        except Exception as e:
            self._pending.pop(req_id, None)
            return f"Lỗi gửi lệnh tới máy tính qua Cloud Relay: {e}"


pc_relay = PcRelayManager()
register_pc_relay_handler(pc_relay.execute_command)


async def _persist_tenants_only() -> None:
    await hub._persist_state(save_tenants=True, save_pending=False)


tuya_hub = TuyaSmartHomeHub(
    get_worker_fn=lambda tid: hub.workers.get(tid),
    persist_fn=_persist_tenants_only,
)
register_smart_home_handler(tuya_hub.execute_tool)


async def handle_tuya_qr_start(request: web.Request) -> web.Response:
    _require_admin(request)
    try:
        body = await request.json()
    except Exception:
        return web.json_response({"ok": False, "error": "Payload JSON không hợp lệ."}, status=400)
    tid = str((body.get("id") or "") if isinstance(body, dict) else "").strip()
    user_code = str((body.get("user_code") or "") if isinstance(body, dict) else "").strip()
    if tid and tid not in hub.workers:
        return web.json_response({"ok": False, "error": "Không tìm thấy robot."}, status=404)
    res = await tuya_hub.start_qr_login(user_code)
    return web.json_response(res, status=200 if res.get("ok") else 400)


async def handle_tuya_qr_poll(request: web.Request) -> web.Response:
    _require_admin(request)
    try:
        body = await request.json()
    except Exception:
        return web.json_response({"ok": False, "error": "Payload JSON không hợp lệ."}, status=400)
    tid = str((body.get("id") or "") if isinstance(body, dict) else "").strip()
    user_code = str((body.get("user_code") or "") if isinstance(body, dict) else "").strip()
    qr_token = str((body.get("qr_token") or "") if isinstance(body, dict) else "").strip()
    res = await tuya_hub.poll_qr_login(tid, user_code, qr_token)
    if res.get("status") == "linked":
        w = hub.workers.get(tid)
        if w:
            res["device"] = w.to_admin_dict()
    return web.json_response(res, status=200 if res.get("ok") else 400)


async def handle_tuya_devices(request: web.Request) -> web.Response:
    _require_admin(request)
    tid = (request.query.get("id") or "").strip()
    w = hub.workers.get(tid)
    if not w:
        return web.json_response({"ok": False, "error": "Không tìm thấy robot."}, status=404)
    if not w.is_tuya_linked():
        return web.json_response({"ok": True, "linked": False, "devices": [], "scenes": []})
    force = request.query.get("refresh", "1") != "0"
    try:
        devs = await tuya_hub.list_devices_structured(tid, force_refresh=force)
        scenes = await tuya_hub.list_scenes_structured(tid)
        return web.json_response({
            "ok": True,
            "linked": True,
            "user_code": str((w.tuya_auth or {}).get("user_code") or ""),
            "devices": devs,
            "scenes": scenes,
        })
    except Exception as e:
        return web.json_response({"ok": False, "linked": True, "error": str(e)}, status=400)


async def handle_tuya_control(request: web.Request) -> web.Response:
    _require_admin(request)
    try:
        body = await request.json()
    except Exception:
        return web.json_response({"ok": False, "error": "Payload JSON không hợp lệ."}, status=400)
    tid = str((body.get("id") or "") if isinstance(body, dict) else "").strip()
    if tid not in hub.workers:
        return web.json_response({"ok": False, "error": "Không tìm thấy robot."}, status=404)
    args = {
        "action": body.get("action") or "toggle",
        "device": body.get("device") or "",
        "value": body.get("value"),
    }
    out = await tuya_hub.execute_tool(args, session_id=tid)
    return web.json_response({"ok": True, "output": out})


async def handle_tuya_alias(request: web.Request) -> web.Response:
    _require_admin(request)
    try:
        body = await request.json()
    except Exception:
        return web.json_response({"ok": False, "error": "Payload JSON không hợp lệ."}, status=400)
    tid = str((body.get("id") or "") if isinstance(body, dict) else "").strip()
    dev_id = str((body.get("device_id") or "") if isinstance(body, dict) else "").strip()
    alias = str((body.get("alias") or "") if isinstance(body, dict) else "").strip()[:80]
    w = hub.workers.get(tid)
    if not w or not w.is_tuya_linked():
        return web.json_response({"ok": False, "error": "Robot chưa liên kết Tuya."}, status=404)
    aliases = w.tuya_auth.setdefault("aliases", {})
    if alias:
        aliases[dev_id] = alias
    else:
        aliases.pop(dev_id, None)
    await hub._persist_state(save_tenants=True, save_pending=False)
    return web.json_response({"ok": True, "aliases": aliases})


async def handle_tuya_copy(request: web.Request) -> web.Response:
    """Cho phep Admin dung chung 1 tai khoan nha thong minh Tuya giua nhieu robot cua cung chu nha."""
    _require_admin(request)
    try:
        body = await request.json()
    except Exception:
        return web.json_response({"ok": False, "error": "Payload JSON không hợp lệ."}, status=400)
    src_id = str((body.get("source_id") or "") if isinstance(body, dict) else "").strip()
    dst_id = str((body.get("target_id") or "") if isinstance(body, dict) else "").strip()
    src = hub.workers.get(src_id)
    dst = hub.workers.get(dst_id)
    if not src or not dst:
        return web.json_response({"ok": False, "error": "Không tìm thấy robot nguồn/đích."}, status=404)
    if not src.is_tuya_linked():
        return web.json_response({"ok": False, "error": "Robot nguồn chưa liên kết Tuya."}, status=400)
    dst.tuya_auth = json.loads(json.dumps(src.tuya_auth))
    tuya_hub.invalidate_tenant(dst_id)
    await hub._persist_state(save_tenants=True, save_pending=False)
    return web.json_response({"ok": True, "device": dst.to_admin_dict()})


async def handle_tuya_unlink(request: web.Request) -> web.Response:
    _require_admin(request)
    try:
        body = await request.json()
    except Exception:
        return web.json_response({"ok": False, "error": "Payload JSON không hợp lệ."}, status=400)
    tid = str((body.get("id") or "") if isinstance(body, dict) else "").strip()
    w = hub.workers.get(tid)
    if not w:
        return web.json_response({"ok": False, "error": "Không tìm thấy robot."}, status=404)
    w.tuya_auth = None
    tuya_hub.invalidate_tenant(tid)
    await hub._persist_state(save_tenants=True, save_pending=False)
    return web.json_response({"ok": True, "device": w.to_admin_dict()})


async def handle_set_pc_token(request: web.Request) -> web.Response:
    _require_admin(request)
    try:
        body = await request.json()
    except Exception:
        return web.json_response({"ok": False, "error": "Payload JSON không hợp lệ."}, status=400)
    tid = str((body.get("id") or "") if isinstance(body, dict) else "").strip()
    w = hub.workers.get(tid)
    if not w:
        return web.json_response({"ok": False, "error": "Không tìm thấy thiết bị."}, status=404)
    new_tok = str((body.get("pc_token") or "") if isinstance(body, dict) else "").strip()
    if not new_tok:
        new_tok = "pc_" + secrets.token_hex(6)
    if len(new_tok) < 4 or len(new_tok) > 64 or " " in new_tok:
        return web.json_response({"ok": False, "error": "Mã pc_token phải từ 4-64 ký tự và không chứa dấu cách."}, status=400)
    # Cho phep Admin chu dong gan chung 1 ma pc_token (vd: 'kieninvent') cho nhieu robot cua cung 1 chu so huu
    old_tok = w.pc_token
    w.pc_token = new_tok
    if old_tok != new_tok:
        # Chi ngat ket noi cu neu khong con robot nao khac dang dung old_tok
        if not any(other.tid != w.tid and other.pc_token == old_tok for other in hub.workers.values()):
            await pc_relay.disconnect_token(old_tok)
    await hub._persist_state(save_tenants=True, save_pending=False)
    return web.json_response({"ok": True, "device": w.to_admin_dict()})


async def on_startup(app: web.Application):
    await hub.initialize()


async def on_cleanup(app: web.Application):
    for w in list(hub.workers.values()):
        await w.stop()


@web.middleware
async def cors_middleware(request: web.Request, handler):
    if request.path.startswith("/ws/"):
        return await handler(request)
    cors_headers = {
        "Access-Control-Allow-Origin": "*",
        "Access-Control-Allow-Methods": "GET, POST, OPTIONS",
        "Access-Control-Allow-Headers": "Content-Type, Authorization",
        "Access-Control-Max-Age": "86400",
    }
    if request.method == "OPTIONS":
        return web.Response(status=204, headers=cors_headers)
    try:
        resp = await handler(request)
        if isinstance(resp, web.WebSocketResponse):
            return resp
        resp.headers.update(cors_headers)
        return resp
    except web.HTTPException as ex:
        ex.headers.update(cors_headers)
        raise ex
    except Exception as e:
        logger.exception("Unhandled error on %s %s: %s", request.method, request.path, e)
        return web.json_response({"ok": False, "error": "Lỗi máy chủ nội bộ."}, status=500, headers=cors_headers)


def create_app() -> web.Application:
    app = web.Application(middlewares=[cors_middleware])
    app.on_startup.append(on_startup)
    app.on_cleanup.append(on_cleanup)

    app.router.add_get("/", handle_index)
    app.router.add_get("/health", handle_health)
    app.router.add_get("/ws/pc-agent", pc_relay.handle_ws)
    app.router.add_get("/api/public/status", handle_public_status)
    app.router.add_post("/api/public/register", handle_public_register)
    app.router.add_post("/api/auth/login", handle_login)
    app.router.add_post("/api/admin/password", handle_change_password)
    app.router.add_get("/api/status", handle_status)
    app.router.add_post("/api/devices", handle_register_device)
    app.router.add_post("/api/devices/delete", handle_delete_device)
    app.router.add_post("/api/devices/pc_token", handle_set_pc_token)
    app.router.add_post("/api/tuya/qr/start", handle_tuya_qr_start)
    app.router.add_post("/api/tuya/qr/poll", handle_tuya_qr_poll)
    app.router.add_get("/api/tuya/devices", handle_tuya_devices)
    app.router.add_post("/api/tuya/control", handle_tuya_control)
    app.router.add_post("/api/tuya/alias", handle_tuya_alias)
    app.router.add_post("/api/tuya/copy", handle_tuya_copy)
    app.router.add_post("/api/tuya/unlink", handle_tuya_unlink)
    app.router.add_post("/api/pending/approve", handle_approve_pending)
    app.router.add_post("/api/pending/reject", handle_reject_pending)
    app.router.add_post("/api/tools/test", handle_test_tool)
    return app


if __name__ == "__main__":
    logger.info("Starting XiaoZhi Private Admin MCP Hub on 0.0.0.0:%d", PORT)
    web.run_app(create_app(), host="0.0.0.0", port=PORT, access_log=None)
