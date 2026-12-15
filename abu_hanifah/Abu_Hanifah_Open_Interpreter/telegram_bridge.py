"""Zero-trust Telegram Bot bridge allowing authorized remote control via AgentBrain & agy."""

from __future__ import annotations

import asyncio
from pathlib import Path
import re
import threading

import aiohttp

from config import BASE_DIR, Settings
from checkpoint_manager import rollback_last_checkpoint
from persistent_memory import sanitize_memory_text
from skill_learner import list_skills

_IMG_PATH_RE = re.compile(r"([A-Za-z]:\\[^\s\"'<>|]+?\.(?:png|jpg|jpeg))", re.IGNORECASE)
_RATE_WINDOW_SEC = 2.0


def is_authorized_chat(chat_id: int, allowed_ids: tuple[int, ...]) -> bool:
    """Deny by default: return True ONLY when allowed_ids is non-empty and contains chat_id."""
    if not allowed_ids:
        return False
    return int(chat_id) in allowed_ids


class TelegramRemoteBridge:
    """Async Telegram long-polling bot connected to Abu Hanifah AgentBrain."""

    def __init__(self, settings: Settings, brain, bridge, session_factory=None) -> None:
        self.settings = settings
        self.brain = brain
        self.bridge = bridge
        self._session_factory = session_factory
        self._pending_rollback_chats: set[int] = set()
        self._last_msg_at: dict[int, float] = {}

    @property
    def _api_base(self) -> str:
        return f"https://api.telegram.org/bot{self.settings.telegram_bot_token}"

    async def _api_json(self, session: aiohttp.ClientSession, method: str, payload: dict | None = None) -> dict:
        url = f"{self._api_base}/{method}"
        async with session.post(url, json=payload or {}, timeout=aiohttp.ClientTimeout(total=40)) as resp:
            data = await resp.json()
            return data if isinstance(data, dict) else {}

    async def send_text(self, session: aiohttp.ClientSession, chat_id: int, text: str) -> None:
        safe = sanitize_memory_text(text)[:3900] or "(Tiada jawapan)"
        await self._api_json(session, "sendMessage", {"chat_id": chat_id, "text": safe})

    async def maybe_send_screenshot(self, session: aiohttp.ClientSession, chat_id: int, reply_text: str) -> None:
        ws = Path(self.settings.workspace_root).resolve()
        for raw_p in _IMG_PATH_RE.findall(reply_text or "")[:2]:
            img = Path(raw_p).resolve()
            if img.is_file() and str(img).startswith(str(ws)) and img.stat().st_size <= 8_000_000:
                form = aiohttp.FormData()
                form.add_field("chat_id", str(chat_id))
                with img.open("rb") as fh:
                    form.add_field("photo", fh, filename=img.name)
                    async with session.post(f"{self._api_base}/sendPhoto", data=form, timeout=aiohttp.ClientTimeout(total=30)):
                        pass

    async def handle_message(self, chat_id: int, text: str, now_ts: float | None = None) -> str:
        """Validate access, apply rate limits & rollback safety, and dispatch command."""
        if not is_authorized_chat(chat_id, self.settings.telegram_allowed_chat_ids):
            print(f"[Telegram Auth Denied] Akses tanpa izin daripada chat_id={chat_id}", flush=True)
            return ""
        now = float(now_ts if now_ts is not None else asyncio.get_running_loop().time())
        if (now - self._last_msg_at.get(chat_id, -999.0)) < _RATE_WINDOW_SEC:
            return "Tunggu 2 saat sebelum arahan seterusnya, Tuan."
        self._last_msg_at[chat_id] = now

        msg = (text or "").strip()[:3000]
        if not msg:
            return ""
        low = msg.lower()
        if low in {"/start", "/help"}:
            return (
                "Assalamualaikum Tuan. Abu Hanifah Telegram aktif.\n"
                "Arahan cepat: /status | /skills | /price NESTLE | /heavy <arahan> | /rollback\n"
                "Atau taip arahan terus seperti biasa."
            )
        if low == "/status":
            caps = self.bridge.check_capabilities()
            return f"Status Abu Hanifah:\nModel DeepSeek: {self.settings.deepseek_model}\nCaps: {caps}"
        if low == "/skills":
            names = list_skills(self.settings.memory_root / "skills")
            return f"Skill sedia ada: {', '.join(names)}." if names else "Tiada skill direkodkan."
        if low == "/rollback":
            self._pending_rollback_chats.add(chat_id)
            return "Sila balas /confirm_rollback untuk sahkan pemulihan checkpoint terakhir."
        if low in {"/snapshot", "/screen", "/skrin"}:
            msg = "snapshot"
        if low.startswith("/research "):
            msg = f"research {msg[10:].strip()}"
        if low == "/confirm_rollback":
            if chat_id not in self._pending_rollback_chats:
                return "Tiada permintaan /rollback yang aktif. Taip /rollback dahulu."
            self._pending_rollback_chats.discard(chat_id)
            _ok, rb_msg = await asyncio.to_thread(rollback_last_checkpoint, self.settings.workspace_root, BASE_DIR)
            return sanitize_memory_text(rb_msg)
        self._pending_rollback_chats.discard(chat_id)

        if low.startswith("/price "):
            ticker = re.sub(r"[^A-Za-z0-9.\- ]+", "", msg[7:].strip())[:30]
            msg = f"Jalankan cdp_chart_tool.py price --query {ticker} dan maklumkan harganya."
        elif low.startswith("/heavy "):
            heavy_cmd = msg[7:].strip()
            res = await asyncio.to_thread(self.bridge.send_to_antigravity, heavy_cmd)
            return sanitize_memory_text(res.message)

        reply = await asyncio.to_thread(self.brain.process_command, msg)
        return sanitize_memory_text(reply)
    async def process_update(self, session: aiohttp.ClientSession, upd: dict) -> int | None:
        """Process one Telegram update dictionary safely and return next offset."""
        uid = upd.get("update_id")
        msg = upd.get("message") or {}
        chat_id = (msg.get("chat") or {}).get("id")
        text = msg.get("text") or ""
        if isinstance(chat_id, int) and text:
            if hasattr(self.brain, "last_snapshot_path"):
                self.brain.last_snapshot_path = None
            reply = await self.handle_message(chat_id, text)
            if reply:
                await self.send_text(session, chat_id, reply)
                photo = getattr(self.brain, "last_snapshot_path", None) or reply
                await self.maybe_send_screenshot(session, chat_id, photo)
        return (int(uid) + 1) if isinstance(uid, int) else None

    async def poll_forever(self, stop_event: asyncio.Event | None = None) -> None:
        """Run long-polling loop against Telegram Bot API until stopped."""
        if not self.settings.telegram_bot_token:
            raise RuntimeError("TELEGRAM_BOT_TOKEN tiada dalam .env.")
        if not self.settings.telegram_allowed_chat_ids:
            raise RuntimeError("TELEGRAM_ALLOWED_CHAT_IDS kosong — akses ditolak demi keselamatan (Deny by Default).")
        offset = 0
        async with aiohttp.ClientSession() as session:
            print(f"[Telegram Bot Aktif] Chat dibenarkan: {self.settings.telegram_allowed_chat_ids}", flush=True)
            while not (stop_event and stop_event.is_set()):
                try:
                    data = await self._api_json(session, "getUpdates", {"offset": offset, "timeout": 25, "allowed_updates": ["message"]})
                    for upd in data.get("result") or []:
                        nxt = await self.process_update(session, upd)
                        if nxt is not None:
                            offset = nxt
                except asyncio.CancelledError:
                    break
                except Exception as exc:
                    print(f"[Telegram Poller Amaran]: {type(exc).__name__}", flush=True)
                    await asyncio.sleep(3.0)


def start_telegram_daemon(settings: Settings, brain, bridge) -> threading.Thread | None:
    """Launch background Telegram bot thread only when token and allowlist are both configured."""
    if not settings.telegram_bot_token or not settings.telegram_allowed_chat_ids:
        return None
    bot = TelegramRemoteBridge(settings, brain, bridge)
    thread = threading.Thread(target=lambda: asyncio.run(bot.poll_forever()), daemon=True, name="abu-hanifah-telegram")
    thread.start()
    return thread
