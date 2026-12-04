"""
XiaoZhi Vietnam MCP Hub (Multi-Tenant Cloud Bridge + Shop Assistant + Web Portal)
- Chi phí duy trì: 0đ/tháng (Tương thích HuggingFace Spaces Free 2vCPU/16GB & Render Free + GitHub Keep-Alive)
- Phục vụ đồng thời hàng trăm Robot ESP32 qua giao thức wss://api.xiaozhi.me/mcp/?token=...
- Bảo mật đa người dùng: Token của từng khách được mã hóa ẩn trên giao diện công khai; chỉ ai có đúng MCP Endpoint mới sửa được thông tin Shop của mình.
- Lưu trữ bền vững: File JSON cục bộ + Biến môi trường DEFAULT_MCP_ENDPOINTS + Tự động đồng bộ GitHub Gist miễn phí (nếu cấu hình GITHUB_GIST_TOKEN & GITHUB_GIST_ID).
"""

import asyncio
import hashlib
import json
import logging
import os
import time
from pathlib import Path
from typing import Any

import aiohttp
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

GIST_TOKEN = os.environ.get("GITHUB_GIST_TOKEN", "").strip()
GIST_ID = os.environ.get("GITHUB_GIST_ID", "").strip()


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
        self.name: str = meta.get("name") or f"Robot-{self.tid[:6]}"
        self.shop_profile: dict[str, Any] = meta.get("shop_profile") or {}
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
            "shop_profile": self.shop_profile,
            "created_at": self.created_at,
            "tool_calls": self.tool_calls,
        }

    def to_public_dict(self) -> dict[str, Any]:
        return {
            "id": self.tid,
            "name": self.name,
            "masked_endpoint": mask_endpoint(self.endpoint),
            "connected": self.connected,
            "tool_calls": self.tool_calls,
            "last_tool_name": self.last_tool_name,
            "last_error": self.last_error,
            "shop_name": self.shop_profile.get("shop_name", ""),
            "has_shop": bool(self.shop_profile.get("shop_name") or self.shop_profile.get("products")),
        }

    def start(self):
        if self._task is None or self._task.done():
            self._stop_event.clear()
            self._task = asyncio.create_task(self._run_loop(), name=f"mcp-{self.tid}")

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

    async def notify_tools_changed(self):
        if self._ws is not None and self.connected:
            try:
                msg = {"jsonrpc": "2.0", "method": "notifications/tools/list_changed"}
                await self._ws.send(json.dumps(msg, ensure_ascii=False))
            except Exception:
                pass

    async def _handle_jsonrpc(self, raw_msg: str) -> str | None:
        try:
            req = json.loads(raw_msg)
        except Exception:
            return None

        method = req.get("method", "")
        msg_id = req.get("id")
        params = req.get("params") or {}

        # Notifications (no id) require no response
        if msg_id is None:
            return None

        if method == "initialize":
            client_proto = params.get("protocolVersion") or "2024-11-05"
            res = {
                "protocolVersion": client_proto,
                "capabilities": {"tools": {"listChanged": True}},
                "serverInfo": {"name": "xiaozhi-vn-mcp-hub", "version": "2.0.0"},
            }
            return json.dumps({"jsonrpc": "2.0", "id": msg_id, "result": res}, ensure_ascii=False)

        if method == "ping":
            return json.dumps({"jsonrpc": "2.0", "id": msg_id, "result": {}}, ensure_ascii=False)

        if method == "tools/list":
            tools = build_mcp_tools_schema(self.shop_profile)
            return json.dumps({"jsonrpc": "2.0", "id": msg_id, "result": {"tools": tools}}, ensure_ascii=False)

        if method == "tools/call":
            t_name = params.get("name", "")
            t_args = params.get("arguments") or {}
            self.tool_calls += 1
            self.last_tool_name = t_name
            logger.info("[%s | %s] Calling tool '%s' args=%s", self.name, self.tid[:6], t_name, t_args)
            try:
                output_text = await execute_mcp_tool(t_name, t_args, self.shop_profile)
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

        # Fallback for unsupported methods (resources/list, prompts/list, etc.)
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

    async def _run_loop(self):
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
                    logger.info("[%s] Connected LIVE to xiaozhi.me MCP!", self.name)

                    async for raw in ws:
                        if isinstance(raw, bytes):
                            raw = raw.decode("utf-8", "ignore")
                        # Handle concurrently so slow external HTTP doesn't block WebSocket pings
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

    async def initialize(self):
        records: list[dict[str, Any]] = []

        # 1. Try restoring from GitHub Gist if configured (survives ephemeral free cloud restarts!)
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
                            logger.info("Restored %d tenants from GitHub Gist backup", len(records))
            except Exception as e:
                logger.warning("GitHub Gist restore skipped: %s", e)

        # 2. Fallback to local disk JSON
        if not records and STORE_PATH.exists():
            try:
                records = json.loads(STORE_PATH.read_text(encoding="utf-8"))
                logger.info("Loaded %d tenants from %s", len(records), STORE_PATH)
            except Exception as e:
                logger.warning("Local store load error: %s", e)

        for item in records:
            ep = (item.get("endpoint") or "").strip()
            if ep.startswith("ws://") or ep.startswith("wss://"):
                w = TenantWorker(self, ep, item)
                self.workers[w.tid] = w
                w.start()

        # 3. Auto-register any DEFAULT_MCP_ENDPOINTS from environment variable
        env_eps = os.environ.get("DEFAULT_MCP_ENDPOINTS", "") or os.environ.get("MCP_ENDPOINT", "")
        for idx, raw_ep in enumerate(env_eps.split(",")):
            ep = raw_ep.strip()
            if ep.startswith("ws://") or ep.startswith("wss://"):
                tid = tenant_id_from_endpoint(ep)
                if tid not in self.workers:
                    w = TenantWorker(self, ep, {"name": f"Robot-Mặc-Định-{idx + 1}"})
                    self.workers[tid] = w
                    w.start()

        if self.workers:
            await self.save()

    async def save(self):
        async with self._save_lock:
            payload = [w.to_storage_dict() for w in self.workers.values()]
            txt = json.dumps(payload, ensure_ascii=False, indent=2)
            STORE_PATH.write_text(txt, encoding="utf-8")

            if GIST_TOKEN and GIST_ID:
                asyncio.create_task(self._sync_to_gist(txt))

    async def _sync_to_gist(self, txt: str):
        try:
            async with httpx.AsyncClient(timeout=8.0) as client:
                await client.patch(
                    f"https://api.github.com/gists/{GIST_ID}",
                    headers={"Authorization": f"Bearer {GIST_TOKEN}", "Accept": "application/vnd.github+json"},
                    json={"files": {"tenants.json": {"content": txt}}},
                )
        except Exception as e:
            logger.warning("GitHub Gist sync warning: %s", e)

    async def upsert_device(self, endpoint: str, name: str, shop_profile: dict[str, Any] | None = None) -> TenantWorker:
        ep = endpoint.strip()
        if not (ep.startswith("wss://") or ep.startswith("ws://")):
            raise ValueError("MCP Endpoint phải bắt đầu bằng wss:// hoặc ws:// (lấy trên xiaozhi.me)")
        tid = tenant_id_from_endpoint(ep)
        existing = self.workers.get(tid)
        if existing:
            if name.strip():
                existing.name = name.strip()
            if shop_profile is not None:
                existing.shop_profile = shop_profile
                await existing.notify_tools_changed()
            existing.start()
            await self.save()
            return existing

        w = TenantWorker(self, ep, {"name": name.strip() or f"Robot-{tid[:6]}", "shop_profile": shop_profile or {}})
        self.workers[tid] = w
        w.start()
        await self.save()
        return w

    async def remove_device(self, endpoint: str) -> bool:
        tid = tenant_id_from_endpoint(endpoint.strip())
        w = self.workers.pop(tid, None)
        if not w:
            return False
        await w.stop()
        await self.save()
        return True

    def get_by_endpoint(self, endpoint: str) -> TenantWorker | None:
        return self.workers.get(tenant_id_from_endpoint(endpoint.strip()))


hub = McpHubManager()
STATIC_DIR = Path(__file__).parent / "static"


async def handle_index(request: web.Request) -> web.Response:
    html_file = STATIC_DIR / "index.html"
    if not html_file.exists():
        html_file = Path(__file__).parent / "index.html"
    return web.FileResponse(html_file)


async def handle_status(request: web.Request) -> web.Response:
    devices = [w.to_public_dict() for w in hub.workers.values()]
    online_count = sum(1 for d in devices if d["connected"])
    total_calls = sum(d["tool_calls"] for d in devices)
    return web.json_response(
        {
            "ok": True,
            "service": "XiaoZhi Vietnam MCP Hub",
            "uptime_sec": int(time.time() - hub.started_at),
            "total_devices": len(devices),
            "online_devices": online_count,
            "total_tool_calls": total_calls,
            "gist_backup_enabled": bool(GIST_TOKEN and GIST_ID),
            "devices": devices,
        }
    )


async def handle_register_device(request: web.Request) -> web.Response:
    try:
        body = await request.json()
        ep = (body.get("endpoint") or "").strip()
        name = (body.get("name") or "").strip()
        w = await hub.upsert_device(ep, name)
        await asyncio.sleep(0.8)  # Give WebSocket handshake a moment to complete
        return web.json_response({"ok": True, "device": w.to_public_dict(), "shop_profile": w.shop_profile})
    except Exception as e:
        return web.json_response({"ok": False, "error": str(e)}, status=400)


async def handle_get_shop(request: web.Request) -> web.Response:
    body = await request.json()
    ep = (body.get("endpoint") or "").strip()
    w = hub.get_by_endpoint(ep)
    if not w:
        return web.json_response({"ok": False, "error": "Endpoint này chưa được đăng ký trên hệ thống."}, status=404)
    return web.json_response({"ok": True, "name": w.name, "shop_profile": w.shop_profile})


async def handle_save_shop(request: web.Request) -> web.Response:
    try:
        body = await request.json()
        ep = (body.get("endpoint") or "").strip()
        name = (body.get("name") or "").strip()
        shop_profile = body.get("shop_profile") or {}
        w = await hub.upsert_device(ep, name, shop_profile=shop_profile)
        return web.json_response({"ok": True, "device": w.to_public_dict(), "shop_profile": w.shop_profile})
    except Exception as e:
        return web.json_response({"ok": False, "error": str(e)}, status=400)


async def handle_delete_device(request: web.Request) -> web.Response:
    body = await request.json()
    ep = (body.get("endpoint") or "").strip()
    removed = await hub.remove_device(ep)
    if not removed:
        return web.json_response({"ok": False, "error": "Không tìm thấy thiết bị với Endpoint này."}, status=404)
    return web.json_response({"ok": True})


async def handle_test_tool(request: web.Request) -> web.Response:
    try:
        body = await request.json()
        tool_name = body.get("tool") or "get_gold_price"
        args = body.get("arguments") or {}
        ep = (body.get("endpoint") or "").strip()
        w = hub.get_by_endpoint(ep) if ep else None
        shop = w.shop_profile if w else (body.get("shop_profile") or {})
        out = await execute_mcp_tool(tool_name, args, shop)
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
        resp = await handler(request)
    resp.headers["Access-Control-Allow-Origin"] = "*"
    resp.headers["Access-Control-Allow-Methods"] = "GET, POST, OPTIONS"
    resp.headers["Access-Control-Allow-Headers"] = "Content-Type, Authorization"
    return resp


def create_app() -> web.Application:
    app = web.Application(middlewares=[cors_middleware])
    app.on_startup.append(on_startup)
    app.on_cleanup.append(on_cleanup)

    app.router.add_get("/", handle_index)
    app.router.add_get("/health", handle_status)
    app.router.add_get("/api/status", handle_status)
    app.router.add_post("/api/devices", handle_register_device)
    app.router.add_post("/api/devices/delete", handle_delete_device)
    app.router.add_post("/api/shop/get", handle_get_shop)
    app.router.add_post("/api/shop/save", handle_save_shop)
    app.router.add_post("/api/tools/test", handle_test_tool)
    return app


if __name__ == "__main__":
    logger.info("Starting XiaoZhi Vietnam MCP Hub on 0.0.0.0:%d", PORT)
    web.run_app(create_app(), host="0.0.0.0", port=PORT, access_log=None)
