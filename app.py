"""
XiaoZhi Vietnam Private Admin MCP Hub (21 Real-Time Tools - Owner Only)
- Bảo mật riêng tư tuyệt đối: Toàn bộ trang quản trị & API được khóa bằng mật khẩu Admin (chỉ chủ shop mới đăng nhập và kích hoạt MCP Endpoint cho khách mua robot).
- Kho 21 công cụ MCP thực tế (Thời tiết, AQI, Vàng, Xăng, Tỷ giá, Quy đổi tiền, Lãi suất NH, Crypto, Fear & Greed, Chứng khoán VN/TG, Hàng hóa, Tài chính, Thời sự, Thể thao, Xổ số, Âm lịch, Biển số xe, Mã vùng, Tra số ĐT, Bách khoa & Thơ Việt Nam).
- Tách biệt hoàn toàn khỏi Web điều khiển QR nội bộ của Robot; đã gỡ bỏ hoàn toàn phần Shop trên Hub.
"""

import asyncio
import hashlib
import hmac
import json
import logging
import os
import secrets
import time
from pathlib import Path
from typing import Any

from aiohttp import web
import httpx
import websockets

from tools_vn import build_mcp_tools_schema, execute_mcp_tool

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

GIST_TOKEN = os.environ.get("GITHUB_GIST_TOKEN", "").strip()
GIST_ID = os.environ.get("GITHUB_GIST_ID", "").strip()
DEFAULT_ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD", "admin8888").strip() or "admin8888"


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

        self.connected: bool = False
        self.last_error: str = ""
        self.last_connected_at: float = 0.0
        self.tool_calls: int = int(meta.get("tool_calls") or 0)
        self.last_tool_name: str = ""
        self._ws: Any = None
        self._task: asyncio.Task | None = None
        self._stop_event = asyncio.Event()

    def to_storage_dict(self) -> dict[str, Any]:
        return {
            "endpoint": self.endpoint,
            "name": self.name,
            "note": self.note,
            "created_at": self.created_at,
            "tool_calls": self.tool_calls,
        }

    def to_admin_dict(self) -> dict[str, Any]:
        return {
            "id": self.tid,
            "name": self.name,
            "note": self.note,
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
                output_text = await execute_mcp_tool(t_name, t_args)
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
                    logger.info("[%s] Connected LIVE to xiaozhi.me MCP (21 tools active)!", self.name)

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
                            records = json.loads(files["tenants.json"]["content"])
                            logger.info("Restored %d customer devices from GitHub Gist", len(records))
                        if "admin.json" in files and files["admin.json"].get("content"):
                            adm_g = json.loads(files["admin.json"]["content"])
                            if adm_g.get("admin_password") and not os.environ.get("ADMIN_PASSWORD"):
                                self.admin_password = adm_g["admin_password"]
                            if adm_g.get("token_secret"):
                                self.token_secret = adm_g["token_secret"]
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
                records = json.loads(STORE_PATH.read_text(encoding="utf-8"))
                logger.info("Loaded %d customer devices from %s", len(records), STORE_PATH)
            except Exception as e:
                logger.warning("Local store load error: %s", e)

        for idx, item in enumerate(records):
            ep = (item.get("endpoint") or "").strip()
            if ep.startswith("ws://") or ep.startswith("wss://"):
                w = TenantWorker(self, ep, item)
                self.workers[w.tid] = w
                # Stagger startup slightly when managing many devices (avoid connection spike)
                w.start(delay_sec=min(idx * 0.05, 10.0))

        # 3. Auto-register DEFAULT_MCP_ENDPOINTS from environment variable
        env_eps = os.environ.get("DEFAULT_MCP_ENDPOINTS", "") or os.environ.get("MCP_ENDPOINT", "")
        for idx, raw_ep in enumerate(env_eps.split(",")):
            ep = raw_ep.strip()
            if ep.startswith("ws://") or ep.startswith("wss://"):
                tid = tenant_id_from_endpoint(ep)
                if tid not in self.workers:
                    w = TenantWorker(self, ep, {"name": f"Robot-Mặc-Định-{idx + 1}"})
                    self.workers[tid] = w
                    w.start()

        await self.save_admin()
        if self.workers:
            await self.save()

    async def save_admin(self):
        txt = json.dumps({"admin_password": self.admin_password, "token_secret": self.token_secret}, ensure_ascii=False, indent=2)
        ADMIN_PATH.write_text(txt, encoding="utf-8")
        if GIST_TOKEN and GIST_ID:
            asyncio.create_task(self._sync_to_gist({"admin.json": {"content": txt}}))

    async def save(self):
        async with self._save_lock:
            payload = [w.to_storage_dict() for w in self.workers.values()]
            txt = json.dumps(payload, ensure_ascii=False, indent=2)
            STORE_PATH.write_text(txt, encoding="utf-8")
            if GIST_TOKEN and GIST_ID:
                await self._sync_to_gist({"tenants.json": {"content": txt}})

    async def _sync_to_gist(self, files_dict: dict[str, Any]):
        try:
            async with httpx.AsyncClient(timeout=8.0) as client:
                r = await client.patch(
                    f"https://api.github.com/gists/{GIST_ID}",
                    headers={"Authorization": f"Bearer {GIST_TOKEN}", "Accept": "application/vnd.github+json"},
                    json={"files": files_dict},
                )
                if r.status_code == 200:
                    self.gist_sync_error = ""
                else:
                    self.gist_sync_error = f"HTTP {r.status_code}"
                    logger.warning("GitHub Gist sync HTTP %d: %s", r.status_code, r.text[:160])
        except Exception as e:
            self.gist_sync_error = str(e)[:80]
            logger.warning("GitHub Gist sync warning: %s", e)

    async def upsert_device(self, endpoint: str, name: str, note: str = "") -> TenantWorker:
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
            await self.save()
            return existing

        w = TenantWorker(
            self,
            ep,
            {"name": name.strip() or f"Khách-{tid[:6]}", "note": note.strip()},
        )
        self.workers[tid] = w
        w.start()
        await self.save()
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


async def handle_index(request: web.Request) -> web.Response:
    html_file = STATIC_DIR / "index.html"
    if not html_file.exists():
        html_file = Path(__file__).parent / "index.html"
    return web.FileResponse(html_file)


async def handle_health(request: web.Request) -> web.Response:
    # Public keep-alive endpoint — exposes NO device or tenant information
    return web.json_response({"ok": True, "service": "XiaoZhi Private MCP Hub", "tools_count": len(build_mcp_tools_schema())})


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
    body = await request.json()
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


async def handle_delete_device(request: web.Request) -> web.Response:
    _require_admin(request)
    body = await request.json()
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
        out = await execute_mcp_tool(tool_name, args)
        return web.json_response({"ok": True, "tool": tool_name, "output": out})
    except Exception as e:
        return web.json_response({"ok": False, "error": str(e)}, status=400)


async def on_startup(app: web.Application):
    await hub.initialize()


async def on_cleanup(app: web.Application):
    for w in list(hub.workers.values()):
        await w.stop()


@web.middleware
async def cors_middleware(request: web.Request, handler):
    if request.method == "OPTIONS":
        resp = web.Response(status=204)
    else:
        try:
            resp = await handler(request)
        except web.HTTPException as ex:
            resp = ex
    resp.headers["Access-Control-Allow-Origin"] = "*"
    resp.headers["Access-Control-Allow-Methods"] = "GET, POST, OPTIONS"
    resp.headers["Access-Control-Allow-Headers"] = "Content-Type, Authorization"
    return resp


def create_app() -> web.Application:
    app = web.Application(middlewares=[cors_middleware])
    app.on_startup.append(on_startup)
    app.on_cleanup.append(on_cleanup)

    app.router.add_get("/", handle_index)
    app.router.add_get("/health", handle_health)
    app.router.add_post("/api/auth/login", handle_login)
    app.router.add_post("/api/admin/password", handle_change_password)
    app.router.add_get("/api/status", handle_status)
    app.router.add_post("/api/devices", handle_register_device)
    app.router.add_post("/api/devices/delete", handle_delete_device)
    app.router.add_post("/api/tools/test", handle_test_tool)
    return app


if __name__ == "__main__":
    logger.info("Starting XiaoZhi Private Admin MCP Hub on 0.0.0.0:%d", PORT)
    web.run_app(create_app(), host="0.0.0.0", port=PORT, access_log=None)
