"""Authenticated localhost HTTP/WebSocket server for Chrome WebRTC voice UI."""

import asyncio
import hashlib
import hmac
import os
from pathlib import Path
import secrets
import shutil
import socket
import subprocess
from urllib.parse import urlparse
import webbrowser
from aiohttp import web

from agent_brain import AgentBrain
from antigravity_bridge import AntigravityBridge
from config import BASE_DIR, Settings
from persistent_memory import MemoryManager
from voice_io import VoiceEngine
from web_live_bridge import MAX_BINARY_CHUNK_BYTES, WebLiveSessionBridge

WEB_UI_DIR = BASE_DIR / "web_ui"
COOKIE_NAME = "abu_hanifah_live_sid"
ACTIVE_WS_KEY: web.AppKey[set[web.WebSocketResponse]] = web.AppKey("active_ws", set)
ALLOWED_STATIC = {
    "style.css": "text/css",
    "chimes.js": "application/javascript",
    "app.js": "application/javascript",
    "pcm_worklet.js": "application/javascript",
}
SECURITY_HEADERS = {
    "Content-Security-Policy": (
        "default-src 'self'; script-src 'self'; style-src 'self'; "
        "connect-src 'self' ws://127.0.0.1:* ws://localhost:*; "
        "img-src 'self' data:; object-src 'none'; frame-ancestors 'none'"
    ),
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
}


def find_free_port(start: int = 8765, attempts: int = 30) -> int:
    """Find an available loopback TCP port strictly on 127.0.0.1."""
    for port in range(start, start + attempts):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            if sock.connect_ex(("127.0.0.1", port)) != 0:
                return port
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def derive_cookie_secret(auth_token: str) -> str:
    """Derive HttpOnly session cookie value without storing raw bootstrap token."""
    return hmac.new(auth_token.encode("utf-8"), b"abu-hanifah-webrtc-sid", hashlib.sha256).hexdigest()


def is_valid_loopback_host(host_header: str, expected_port: int | None = None) -> bool:
    """Reject non-loopback Host headers to mitigate DNS rebinding attacks."""
    host = (host_header or "").strip().lower()
    if ":" in host:
        hostname, port_str = host.rsplit(":", 1)
        if not port_str.isdigit():
            return False
        if expected_port is not None and int(port_str) != expected_port:
            return False
    else:
        hostname = host
    return hostname in {"127.0.0.1", "localhost"}


def is_valid_ws_origin(origin_header: str | None, expected_port: int | None = None) -> bool:
    """Reject cross-site WebSocket origins to prevent CSWSH."""
    if not origin_header:
        return True
    parsed = urlparse(origin_header)
    if parsed.scheme != "http" or parsed.hostname not in {"127.0.0.1", "localhost"}:
        return False
    if expected_port is not None and parsed.port != expected_port:
        return False
    return True


def open_browser_ui(url: str) -> None:
    """Prefer Google Chrome (for Chromium WebRTC APM) and fall back to default browser."""
    candidates = [
        shutil.which("chrome"),
        shutil.which("chrome.exe"),
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
        os.path.expandvars(r"%LOCALAPPDATA%\Google\Chrome\Application\chrome.exe"),
    ]
    for path in candidates:
        if path and os.path.isfile(path):
            subprocess.Popen(
                [path, "--autoplay-policy=no-user-gesture-required", url],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            return
    webbrowser.open(url)


def create_web_app(
    settings: Settings,
    brain: AgentBrain,
    memory: MemoryManager,
    bridge: AntigravityBridge,
    auth_token: str | None = None,
    expected_port: int | None = None,
    client_factory=None,
    voice: VoiceEngine | None = None,
) -> tuple[web.Application, str]:
    """Create localhost aiohttp app with per-session token, Origin, Host, and CSP guards."""
    token = auth_token or secrets.token_urlsafe(32)
    cookie_val = derive_cookie_secret(token)
    active_ws: set[web.WebSocketResponse] = set()
    shared_voice = voice or VoiceEngine(settings)

    def _is_authenticated(request: web.Request) -> bool:
        q_tok = request.query.get("token", "")
        c_tok = request.cookies.get(COOKIE_NAME, "")
        return bool(
            (q_tok and hmac.compare_digest(q_tok, token))
            or (c_tok and hmac.compare_digest(c_tok, cookie_val))
        )

    @web.middleware
    async def security_middleware(request: web.Request, handler):
        if not is_valid_loopback_host(request.headers.get("Host", ""), expected_port):
            raise web.HTTPForbidden(text="Akses host bukan localhost ditolak.")
        resp = await handler(request)
        if not isinstance(resp, web.WebSocketResponse):
            for k, v in SECURITY_HEADERS.items():
                resp.headers[k] = v
        return resp

    async def handle_index(request: web.Request) -> web.Response:
        if not _is_authenticated(request):
            raise web.HTTPForbidden(text="Token sesi tidak sah atau tamat.")
        html = (WEB_UI_DIR / "index.html").read_text(encoding="utf-8")
        resp = web.Response(text=html, content_type="text/html", charset="utf-8")
        resp.headers["Cache-Control"] = "no-store"
        resp.set_cookie(COOKIE_NAME, cookie_val, httponly=True, samesite="Strict", path="/")
        return resp

    async def handle_static(request: web.Request) -> web.Response:
        filename = request.match_info.get("name", "")
        ctype = ALLOWED_STATIC.get(filename)
        if not ctype:
            raise web.HTTPNotFound()
        text = (WEB_UI_DIR / filename).read_text(encoding="utf-8")
        resp = web.Response(text=text, content_type=ctype, charset="utf-8")
        resp.headers["Cache-Control"] = "no-store"
        return resp

    async def handle_ws(request: web.Request) -> web.WebSocketResponse:
        if not is_valid_ws_origin(request.headers.get("Origin"), expected_port):
            raise web.HTTPForbidden(text="Origin WebSocket tidak dibenarkan.")
        if not _is_authenticated(request):
            raise web.HTTPForbidden(text="Sesi WebSocket tidak disahkan.")
        ws = web.WebSocketResponse(max_msg_size=MAX_BINARY_CHUNK_BYTES, heartbeat=25.0)
        await ws.prepare(request)
        active_ws.add(ws)
        hybrid = request.query.get("mode", "").lower() == "hybrid"
        session_bridge = WebLiveSessionBridge(
            settings, brain, memory, bridge, voice=shared_voice, client_factory=client_factory
        )
        try:
            await session_bridge.handle_websocket(ws, start_in_standby=hybrid)
        finally:
            active_ws.discard(ws)
            await ws.close()
        return ws

    app = web.Application(middlewares=[security_middleware])
    app[ACTIVE_WS_KEY] = active_ws
    app.router.add_get("/", handle_index)
    app.router.add_get("/static/{name}", handle_static)
    app.router.add_get("/ws", handle_ws)
    return app, token


async def run_web_server_async(
    settings: Settings, brain: AgentBrain, memory: MemoryManager, bridge: AntigravityBridge, open_ui: bool = True
) -> None:
    """Start localhost WebRTC server, open Chrome UI, and block until Ctrl+C."""
    port = find_free_port(8765)
    app, token = create_web_app(settings, brain, memory, bridge, expected_port=port)
    runner = web.AppRunner(app, access_log=None)
    await runner.setup()
    site = web.TCPSite(runner, "127.0.0.1", port)
    await site.start()
    url = f"http://127.0.0.1:{port}/?token={token}&autostart=1"
    print(f"[WebRTC UI bersedia di http://127.0.0.1:{port}/ (terikat ketat pada localhost)]", flush=True)
    if open_ui:
        open_browser_ui(url)
    try:
        while True:
            await asyncio.sleep(3600)
    finally:
        for ws in list(app[ACTIVE_WS_KEY]):
            await ws.close()
        await runner.cleanup()


def run_web_mode(
    settings: Settings, brain: AgentBrain, memory: MemoryManager, bridge: AntigravityBridge, open_ui: bool = True
) -> None:
    """Run WebRTC server synchronously with safe Ctrl+C cleanup."""
    if not settings.gemini_api_key:
        raise RuntimeError("GEMINI_API_KEY tiada dalam .env.")
    try:
        asyncio.run(run_web_server_async(settings, brain, memory, bridge, open_ui=open_ui))
    except KeyboardInterrupt:
        pass
    finally:
        memory.save_session_summary("Sesi Gemini Live WebRTC ditutup oleh Tuan.")
