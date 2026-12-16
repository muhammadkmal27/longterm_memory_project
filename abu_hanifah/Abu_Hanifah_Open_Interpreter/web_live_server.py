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
import sys
import threading
import time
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
_INVALID_TOKEN_HTML = """<!DOCTYPE html>
<html lang="ms"><head><meta charset="utf-8"><title>Abu Hanifah Live — Token perlu</title>
<style>body{font-family:Segoe UI,Arial,sans-serif;background:#101820;color:#e8eef2;padding:40px;line-height:1.6}
h1{font-size:20px}code{background:#1e2a35;padding:2px 6px;border-radius:4px}</style></head>
<body><h1>Token sesi tidak sah atau tamat</h1>
<p>Halaman ini hanya boleh dibuka melalui pautan yang mempunyai <code>?token=...</code> yang dijana
oleh pelancar <b>HIDUPKAN_ABU_HANIFAH_WEB.bat</b>.</p>
<p>Chrome sepatutnya dibuka secara automatik dengan token yang betul. Jika anda menaip URL ini
secara manual (atau menggunakan URL dari sesi lama), token tidak akan sepadan kerana token
berbeza setiap kali pelayan dihidupkan.</p>
<p><b>Cara betul:</b> tutup tetingkap terminal lama, kemudian jalankan semula
<code>HIDUPKAN_ABU_HANIFAH_WEB.bat</code> dan gunakan tetingkap Chrome yang dibuka secara automatik.</p>
</body></html>"""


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


def _find_chrome_window(title_fragment: str) -> int | None:
    """Find visible top-level Chrome window whose title contains title_fragment."""
    if sys.platform != "win32":
        return None
    try:
        import ctypes
        from ctypes import wintypes
    except ImportError:
        return None

    user32 = ctypes.windll.user32
    found: list[int] = []
    enum_proc = ctypes.WINFUNCTYPE(ctypes.c_bool, wintypes.HWND, wintypes.LPARAM)

    def _callback(hwnd, _lparam):
        if not user32.IsWindowVisible(hwnd):
            return True
        length = user32.GetWindowTextLengthW(hwnd)
        if length <= 0:
            return True
        buf = ctypes.create_unicode_buffer(length + 1)
        user32.GetWindowTextW(hwnd, buf, length + 1)
        if title_fragment.lower() not in buf.value.lower():
            return True
        # Pastikan ia tetingkap Chrome (bukan VS Code/Notepad dengan tajuk sama).
        cls_buf = ctypes.create_unicode_buffer(64)
        user32.GetClassNameW(hwnd, cls_buf, 64)
        if not cls_buf.value.startswith("Chrome_WidgetWin"):
            return True
        found.append(int(hwnd))
        return False

    user32.EnumWindows(enum_proc(_callback), 0)
    return found[0] if found else None


def bring_chrome_window_to_front(title_fragment: str = "Abu Hanifah Live", timeout: float = 8.0) -> None:
    """Force the newly opened WebRTC Chrome window above other windows (Windows only)."""
    if sys.platform != "win32":
        return

    def _worker() -> None:
        deadline = time.time() + timeout
        while time.time() < deadline:
            hwnd = _find_chrome_window(title_fragment)
            if hwnd:
                try:
                    import ctypes

                    user32 = ctypes.windll.user32
                    kernel32 = ctypes.windll.kernel32
                    SW_RESTORE = 9
                    user32.ShowWindow(hwnd, SW_RESTORE)
                    fg = user32.GetForegroundWindow()
                    cur_tid = kernel32.GetCurrentThreadId()
                    fg_tid = user32.GetWindowThreadProcessId(fg, None)
                    tgt_tid = user32.GetWindowThreadProcessId(hwnd, None)
                    user32.AttachThreadInput(cur_tid, fg_tid, True)
                    user32.AttachThreadInput(cur_tid, tgt_tid, True)
                    user32.BringWindowToTop(hwnd)
                    user32.SetForegroundWindow(hwnd)
                    user32.AttachThreadInput(cur_tid, fg_tid, False)
                    user32.AttachThreadInput(cur_tid, tgt_tid, False)
                except OSError:
                    pass
                return
            time.sleep(0.25)

    threading.Thread(target=_worker, daemon=True).start()


_INTEGRITY_POLICY = {
    0: "Untrusted",
    0x1000: "Low",
    0x2000: "Medium",
    0x3000: "High",
    0x4000: "System",
}


def get_process_integrity_rid() -> int | None:
    """Return the current process Windows integrity level RID (0x1000=Low, 0x2000=Medium).

    Returns None on non-Windows or when the token query fails.
    """
    if sys.platform != "win32":
        return None
    try:
        import ctypes
        from ctypes import wintypes
    except ImportError:
        return None

    try:
        advapi32 = ctypes.windll.advapi32
        kernel32 = ctypes.windll.kernel32
        # argtypes/restype wajib: tanpa ini ctypes memotong pointer 64-bit -> crash.
        advapi32.OpenProcessToken.argtypes = [
            wintypes.HANDLE, wintypes.DWORD, ctypes.POINTER(wintypes.HANDLE)
        ]
        advapi32.OpenProcessToken.restype = wintypes.BOOL
        advapi32.GetTokenInformation.argtypes = [
            wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p,
            wintypes.DWORD, ctypes.POINTER(wintypes.DWORD),
        ]
        advapi32.GetTokenInformation.restype = wintypes.BOOL
        advapi32.GetSidSubAuthorityCount.argtypes = [ctypes.c_void_p]
        advapi32.GetSidSubAuthorityCount.restype = ctypes.POINTER(ctypes.c_ubyte)
        advapi32.GetSidSubAuthority.argtypes = [ctypes.c_void_p, wintypes.DWORD]
        advapi32.GetSidSubAuthority.restype = ctypes.POINTER(wintypes.DWORD)
        kernel32.GetCurrentProcess.restype = wintypes.HANDLE
        kernel32.CloseHandle.argtypes = [wintypes.HANDLE]

        TOKEN_QUERY = 0x0008
        TokenIntegrityLevel = 25
        h_token = wintypes.HANDLE()
        if not advapi32.OpenProcessToken(
            kernel32.GetCurrentProcess(), TOKEN_QUERY, ctypes.byref(h_token)
        ):
            return None
        try:
            size = wintypes.DWORD(0)
            advapi32.GetTokenInformation(h_token, TokenIntegrityLevel, None, 0, ctypes.byref(size))
            if not size.value:
                return None
            buf = ctypes.create_string_buffer(size.value)
            if not advapi32.GetTokenInformation(
                h_token, TokenIntegrityLevel, ctypes.cast(buf, ctypes.c_void_p),
                size, ctypes.byref(size),
            ):
                return None
            psid = ctypes.cast(buf, ctypes.POINTER(ctypes.c_void_p))[0]
            count = advapi32.GetSidSubAuthorityCount(ctypes.c_void_p(psid)).contents.value
            sub = advapi32.GetSidSubAuthority(ctypes.c_void_p(psid), count - 1)
            return int(sub.contents.value)
        finally:
            kernel32.CloseHandle(h_token)
    except Exception:  # noqa: BLE001 - never break the voice loop
        return None


def is_low_integrity_process() -> bool:
    """True when this process runs below Medium integrity (sandbox label leftover).

    A Low-integrity venv python (e.g. right after a sandboxed agent run labelled the
    project folder) cannot launch Chrome properly — Chrome exits immediately and the
    WebRTC UI never opens.
    """
    rid = get_process_integrity_rid()
    return rid is not None and rid < 0x2000


def repair_low_integrity_label(workspace_root) -> bool:
    """Reset the workspace folder integrity label back to Windows default (Medium)."""
    try:
        proc = subprocess.run(
            ["icacls", str(workspace_root), "/setintegritylevel", "Medium"],
            capture_output=True,
            text=True,
            timeout=20,
        )
    except (OSError, subprocess.SubprocessError):
        return False
    return proc.returncode == 0


def warn_and_repair_low_integrity(workspace_root=None) -> bool:
    """Warn + attempt auto-repair when running at Low integrity. Returns True if low."""
    if not is_low_integrity_process():
        return False
    print(
        "[AMARAN] Proses ini berjalan pada integriti rendah (Low integrity) — label "
        "sandbox tertinggal pada folder projek. Chrome tidak boleh dibuka dari proses ini.",
        flush=True,
    )
    if workspace_root is not None and repair_low_integrity_label(workspace_root):
        print(
            "[AMARAN] Label folder sudah dipulihkan ke Medium. "
            "Sila tutup terminal ini dan jalankan semula HIDUPKAN_ABU_HANIFAH.bat.",
            flush=True,
        )
    return True


def open_browser_ui(url: str) -> None:
    """Open the WebRTC UI in a new, visible Chrome window (headful, WebRTC APM)."""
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
                [
                    path,
                    "--autoplay-policy=no-user-gesture-required",
                    url,
                ],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            bring_chrome_window_to_front()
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
            return web.Response(
                text=_INVALID_TOKEN_HTML,
                status=403,
                content_type="text/html",
                charset="utf-8",
            )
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
    warn_and_repair_low_integrity(settings.workspace_root)
    port = find_free_port(8765)
    if port != 8765:
        print(
            f"[AMARAN] Port 8765 sedang digunakan oleh sesi Abu Hanifah lain. "
            f"Saya guna port {port}; token hanya sah untuk sesi ini. "
            f"Tutup tetingkap terminal lama dahulu untuk elak keliru.",
            flush=True,
        )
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
