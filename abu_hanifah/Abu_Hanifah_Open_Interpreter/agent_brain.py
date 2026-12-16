"""Open Interpreter + DeepSeek brain with Smart Router, skills, rollback, and TTS cleaner."""

import re
import threading
import warnings

warnings.filterwarnings("ignore", message="Pydantic serializer warnings", category=UserWarning)

from antigravity_bridge import AntigravityBridge
from brain_helpers import (
    CONFIRM_NO,
    CONFIRM_YES,
    DESTRUCTIVE_HINTS,
    ROLLBACK_HINTS,
    SafePythonLanguage,
    clean_text_for_tts,
    configure_deepseek_llm,
)
from checkpoint_manager import rollback_last_checkpoint
from config import BASE_DIR, Settings, build_system_prompt
from persistent_memory import MemoryManager
from desktop_launcher import launch_desktop_app
from playwright_launcher import match_plain_chrome_site, open_in_plain_chrome
from research_helper import extract_research_query, is_research_request, run_research
from screen_capture import capture_active_screen, encode_image, save_snapshot, to_png_base64
from vision_helper import describe_screen
from skill_learner import (
    find_confident_skill,
    find_skill_desktop_app,
    find_skill_url,
    list_skills,
    load_confident_skills,
    maybe_auto_save_skill,
    save_learned_skill,
)
from gui_control import describe_allowed_actions, handle_gui_command
from task_router import classify_task_route, extract_explicit_mode

_SKILL_SAVE_RE = re.compile(
    r"\b(?:simpan|rekod|ajar|buat|bina|cipta|tulis|tambah|save|add|create)\s+(?:skill|kemahiran)\b",
    re.IGNORECASE,
)
_SKILL_LIST_RE = re.compile(
    r"\b(?:senarai|list|apa|semak)\s+(?:skill|kemahiran)\b|\bskill\s+(?:apa|yang\s+ada)\b",
    re.IGNORECASE,
)
# "Simpan memori" dan "ingat ni" juga menulis fail skill kekal (bukan facts bergolek).
# Alternatif terpanjang didahulukan supaya "kekal" tidak tertinggal dalam tajuk.
_MEMORY_SAVE_RE = re.compile(
    r"\b(?:simpan\s+memori\s+kekal|simpan\s+dalam\s+memori|simpan\s+memori|rekod\s+memori|ingat\s+ni)\b",
    re.IGNORECASE,
)

# Snapshot on demand: tangkap skrin aktif lalu hantar ke DeepSeek vision.
_SNAPSHOT_RE = re.compile(
    r"\b(?:snapshot|screenshot|screen\s?shot|tangkap\s*skrin|tengok\s*skrin|lihat\s*skrin|"
    r"semak\s*skrin|check\s*skrin|skrin\s*saya|apa\s+(?:yang\s+)?(?:ada|nampak)\s+(?:di\s+)?skrin)\b",
    re.IGNORECASE,
)

# Punca Antigravity CLI tidak dapat menyiapkan tugasan berat.
_AGY_DOWN_CODES = frozenset({"AGY_NOT_FOUND", "AGY_AUTH_REQUIRED"})
_AGY_DOWN_HINTS = (
    "kuota",
    "kredit",
    "token",
    "quota",
    "limit",
    "had penggunaan",
    "exceeded",
    "belum dijumpai",
    "perlu log masuk",
)


def _agy_unavailable(result) -> bool:
    """True when Antigravity cannot run at all so DeepSeek should take over."""
    if getattr(result, "ok", True):
        return False
    detail = str(getattr(result, "detail", "") or "")
    if detail in _AGY_DOWN_CODES:
        return True
    if detail == "AGY_TIMEOUT":
        return False
    message = str(getattr(result, "message", "") or "").lower()
    return any(hint in message for hint in _AGY_DOWN_HINTS)


class AgentBrain:
    """Coordinates DeepSeek Open Interpreter, Persistent Memory, and Antigravity."""

    def __init__(self, settings: Settings, memory: MemoryManager, bridge: AntigravityBridge, interpreter_obj=None) -> None:
        self.settings = settings
        self.memory = memory
        self.bridge = bridge
        self._interpreter = interpreter_obj
        self._pending_confirmation_cmd: str | None = None
        self._exec_lock = threading.Lock()
        self.history: list[dict[str, str]] = []
        self.max_history_turns = 12
        self.last_snapshot_path: str | None = None

    def _patch_python_runner(self, interp) -> None:
        term = getattr(getattr(interp, "computer", None), "terminal", None)
        if term is None or not hasattr(term, "languages"):
            return
        term.languages = [
            SafePythonLanguage if getattr(lang, "name", "").lower() == "python" else lang
            for lang in term.languages
        ]
        if hasattr(term, "_active_languages") and isinstance(term._active_languages, dict):
            term._active_languages.pop("python", None)

    def _get_interpreter(self):
        if self._interpreter is None:
            from interpreter import interpreter

            self._interpreter = interpreter
        self._patch_python_runner(self._interpreter)
        self.refresh_instructions()
        return self._interpreter

    def refresh_instructions(self) -> None:
        """Configure DeepSeek LLM settings and reload Otak Abu Hanifah memory."""
        if self._interpreter is None:
            return
        memory_context = self.memory.load_memory_context()
        interp = self._interpreter
        configure_deepseek_llm(interp.llm, self.settings)
        interp.auto_run = self.settings.auto_run_safe_commands
        interp.custom_instructions = build_system_prompt(self.settings, memory_context)

    def _trim_history(self, interp) -> None:
        if len(self.history) > self.max_history_turns * 2:
            self.history = self.history[-(self.max_history_turns * 2) :]
        if hasattr(interp, "messages") and isinstance(interp.messages, list):
            if len(interp.messages) > 28:
                interp.messages = interp.messages[-20:]

    def _handle_memory_or_shortcut(self, text: str) -> str | None:
        lower = text.lower().strip()
        skills_dir = self.settings.memory_root / "skills"

        # "Simpan memori" / "ingat ni" menulis SKILL kekal, bukan facts bergolek
        # (facts ada had 50 dan hanya 8 terkini dimuat semula).
        if _MEMORY_SAVE_RE.search(lower):
            reply = self.save_skill(text)
            self.refresh_instructions()
            return reply

        # Snapshot on demand: tangkap skrin aktif -> DeepSeek vision.
        if _SNAPSHOT_RE.search(lower):
            return self._handle_snapshot(text)

        if any(p in lower for p in ("apa yang awak ingat", "semak memori", "status memori")):
            return self.memory.build_startup_briefing()

        # Arahan skill WAJIB dibereskan sebelum pengesan pelayar, jika tidak ayat
        # seperti "simpan skill buka KLSE screener" akan membuka Chrome.
        if _SKILL_LIST_RE.search(lower):
            names = list_skills(skills_dir)
            return f"Skill sedia ada: {', '.join(names)}." if names else "Belum ada skill direkodkan."
        if _SKILL_SAVE_RE.search(lower):
            return self._save_skill_from_text(text, skills_dir)

        # Research web senyap (headless): carian + rumusan tanpa buka tetingkap.
        if is_research_request(text):
            return self._handle_research(text)

        if any(p in lower for p in ("status antigravity", "semak sambungan antigravity", "semak antigravity cli", "connect dengan antigravity cli", "sambung dengan antigravity cli")):
            caps = self.bridge.check_capabilities()
            cli = caps.get("agy_cli", "tiada di PATH")
            mcp = caps.get("playwright_mcp", "tiada")
            sk = caps.get("skills_count", "0")
            ok_str = "bersambung" if cli != "tiada di PATH" else "belum dijumpai"
            return f"Antigravity CLI {ok_str} di {cli}, Playwright MCP {mcp}, dan {sk} fail skill sedia."

        if any(k in lower for k in ("kredit", "token", "kuota", "quota")) and any(a in lower for a in ("antigravity", "anti gravity", "agy")):
            return self.bridge.check_quota_status().message

        if any(p in lower for p in ("rehat untuk hari ini", "tutup sesi", "simpan sesi")):
            summary = f"Sesi ditutup melalui arahan Tuan ({len(self.history)//2} giliran)."
            return self.memory.save_session_summary(summary)

        if lower.startswith(("hantar ke antigravity", "suruh antigravity", "arahan antigravity")):
            payload = re.sub(
                r"^(hantar\s+ke\s+antigravity|suruh\s+antigravity|arahan\s+antigravity)[:,\s]*",
                "",
                text,
                flags=re.IGNORECASE,
            ).strip()
            return self.bridge.send_to_antigravity(payload).message

        # URL eksplisit dalam arahan mesti dihormati (jangan ganti dengan shortcut).
        explicit_url = re.search(r"https?://[^\s\"'<>)\]]+", text)
        open_verb = any(v in lower for v in ("buka", "open", "lancarkan", "pergi", "singgah"))
        if explicit_url and open_verb:
            _ok, url_msg = open_in_plain_chrome(explicit_url.group(0).rstrip(".,;)"))
            return url_msg

        # Skill aplikasi DESKTOP (cth "buka whatsapp" -> WhatsApp Desktop .exe).
        # Mesti sebelum semakan URL & pengesan Playwright, yang akan memilih WhatsApp Web.
        if not _SKILL_SAVE_RE.search(lower) and open_verb:
            app_hit = find_skill_desktop_app(text, skills_dir)
            if app_hit:
                app_target, _app_title = app_hit
                _ok, app_msg = launch_desktop_app(app_target)
                return app_msg

        # Skill Tuan yang mengandungi URL mengatasi shortcut lalai.
        # Contoh: "buka api deepseek" -> platform.deepseek.com/usage (bukan chat).
        if not _SKILL_SAVE_RE.search(lower) and open_verb:
            hit = find_skill_url(text, skills_dir)
            if hit:
                skill_url, _skill_title = hit
                _ok, skill_msg = open_in_plain_chrome(skill_url)
                return skill_msg

        # Laman AI/video (Gemini, Claude, ChatGPT...) dibuka dalam Chrome BIASA
        # mengikut skill, bukan profil Playwright.
        if not _SKILL_SAVE_RE.search(lower):
            plain_url = match_plain_chrome_site(text)
            if plain_url and open_verb:
                ok, msg = open_in_plain_chrome(plain_url)
                return msg

        pw_key = self.bridge.detect_playwright_launch(text)
        if pw_key:
            target_url = self.bridge.extract_playwright_url(text)
            if target_url:
                return self.bridge.launch_local_system(pw_key, target_url=target_url).message
            return self.bridge.launch_local_system(pw_key).message

        if any(v in lower for v in ("hidupkan", "mulakan", "jalankan", "buka", "lancarkan")):
            if "monitor saham" in lower or "pemantauan saham" in lower:
                return self.bridge.launch_local_system("saham_monitor").message
            if "scan saham" in lower or "imbas saham" in lower:
                return self.bridge.launch_local_system("saham_scan").message
            if "iklan threads" in lower or "threads" in lower:
                key = self.bridge.detect_fast_threads_key(text) or "threads_v2"
                return self.bridge.launch_local_system(key).message

        if "baca watchlist" in lower or "semak watchlist" in lower:
            return self.bridge.read_watchlist_summary().message

        if any(p in lower for p in ("rollback perubahan", "undo perubahan", "pulih checkpoint")):
            _ok, msg = rollback_last_checkpoint(self.settings.workspace_root, BASE_DIR)
            return msg

        return None

    def _snapshot_question(self, text: str) -> str:
        """Strip trigger words so DeepSeek gets a natural question (or empty = default)."""
        question = _SNAPSHOT_RE.sub(" ", text or "")
        question = re.sub(r"[\s,.:;!?\-–—]+", " ", question).strip()
        # Buang kata ganti/penunjuk yang tinggal selepas trigger ("tengok skrin saya, ...").
        question = re.sub(
            r"^(?:(?:tolong|sila|ya|ok|eh|bagi|untuk)\s+)+",
            "",
            question,
            flags=re.IGNORECASE,
        ).strip()
        question = re.sub(
            r"^(?:saya|aku|ni|ini|itu|tu|abuhanifah|abu\s+hanifah)\b[\s,]*",
            "",
            question,
            flags=re.IGNORECASE,
        ).strip()
        question = re.sub(
            r"^(?:(?:sku|nak|mahu)\s+)?(?:tengok|lihat|semak|check|periksa)\s+",
            "",
            question,
            flags=re.IGNORECASE,
        ).strip()
        question = question.strip(" ,.:;!?-–—")
        return question if len(question) >= 3 else ""

    def _handle_snapshot(self, text: str) -> str:
        """Capture the active monitor and ask DeepSeek vision to describe it."""
        if not getattr(self.settings, "vision_enabled", True):
            return "Mod snapshot dimatikan dalam tetapan, Tuan."

        try:
            image, meta = capture_active_screen(
                max_width=getattr(self.settings, "snapshot_max_width", 1400)
            )
        except Exception as exc:  # noqa: BLE001 - never break the voice loop
            return f"Maaf Tuan, saya tak dapat tangkap skrin: {exc}"

        b64_image, _webp_raw, mime = encode_image(image)
        print(
            f"[Snapshot] monitor={meta.get('monitor')} saiz={meta.get('sent')} "
            f"format={mime} payload={len(b64_image)//1024}KB "
            f"soalan='{self._snapshot_question(text) or '(lalai)'}'",
            flush=True,
        )

        ok, reply = describe_screen(
            b64_image, self._snapshot_question(text), self.settings, mime=mime
        )

        # Simpan PNG untuk Telegram (dan debug). Kegagalan simpan tidak menggagalkan jawapan.
        self.last_snapshot_path = None
        try:
            _b64_png, png_bytes = to_png_base64(image)
            path = save_snapshot(png_bytes, self.settings.memory_root / "snapshots")
            self.last_snapshot_path = str(path)
        except OSError:
            pass

        if not ok:
            return f"Maaf Tuan, saya tak dapat baca skrin itu: {reply}"
        return reply

    def _handle_research(self, text: str) -> str:
        """Cari web secara headless, baca beberapa laman, dan rumuskan."""
        if not getattr(self.settings, "research_enabled", True):
            return "Mod research dimatikan dalam tetapan, Tuan."
        query = extract_research_query(text)
        if len(query) < 2:
            return (
                "Apa topik yang Tuan mahu saya research? "
                "Contoh: 'research cara kerja panel solar'."
            )
        ok, reply = run_research(
            query,
            self.settings,
            max_sources=getattr(self.settings, "research_max_sources", 3),
        )
        return reply if ok else f"Maaf Tuan, {reply}"

    def _save_skill_from_text(self, text: str, skills_dir) -> str:
        """Extract title/steps from a skill command and persist it as learned skill."""
        body = _SKILL_SAVE_RE.sub("", text, count=1).strip(" :,.-–—\t")
        body = re.sub(
            r"^(?:untuk|tentang|pasal|mengenai|cara)\s+", "", body, flags=re.IGNORECASE
        ).strip()
        if not body:
            return (
                "Sila beri tajuk dan langkah skill, contoh: "
                "'simpan skill buka KLSE: 1. buka Chrome 2. taip klsescreener.com'."
            )
        return self._save_skill_body(body, skills_dir)

    def save_skill(self, text: str) -> str:
        """Public entry for voice/Live tools: save any note as a permanent skill file."""
        body = _MEMORY_SAVE_RE.sub("", text or "", count=1)
        body = _SKILL_SAVE_RE.sub("", body, count=1)
        body = body.strip(" :,.-–—\t")
        body = re.sub(
            r"^(?:(?:tolong|sila|ya|ok)[\s,]+)*(?:abu\s+hanifah[\s,]*)?", "", body, flags=re.IGNORECASE
        ).strip()
        return self._save_skill_body(body, self.settings.memory_root / "skills")

    def _save_skill_body(self, body: str, skills_dir) -> str:
        """Persist a skill from an already-stripped body (title[:steps])."""
        body = (body or "").strip(" :,.-–—\t")
        body = re.sub(
            r"^(?:(?:tolong|sila|ya|ok)[\s,]+)*(?:abu\s+hanifah[\s,]*)?", "", body, flags=re.IGNORECASE
        ).strip()
        body = re.sub(r"^(?:untuk|tentang|pasal|mengenai|cara)\s+", "", body, flags=re.IGNORECASE).strip()
        if not body:
            return (
                "Sila beri tajuk dan langkah skill, contoh: "
                "'simpan skill buka KLSE: 1. buka Chrome 2. taip klsescreener.com'."
            )

        parts = re.split(r"\s*(?::|->|—|–)\s*", body, maxsplit=1)
        title = parts[0].strip()
        steps = parts[1].strip() if len(parts) > 1 else ""

        if not steps:
            steps = body
            title = " ".join(title.split()[:8])

        _ok, msg = save_learned_skill(skills_dir, title, steps)
        return msg

    def _extract_reply_text(self, result) -> str:
        if isinstance(result, str):
            return result
        if isinstance(result, list):
            parts, consoles = [], []
            for msg in result:
                if not isinstance(msg, dict):
                    continue
                role, mtype = msg.get("role"), msg.get("type", "message")
                content = msg.get("content", "")
                if not isinstance(content, str) or not content.strip():
                    continue
                if role == "assistant" and mtype == "message":
                    parts.append(content.strip())
                elif role == "computer" and mtype == "console":
                    consoles.append(content.strip())
            if parts:
                return " ".join(parts).strip()
            if consoles:
                return f"Hasil sistem: {consoles[-1][-320:]}"
            return ""
        return str(result or "")

    def process_command(self, user_text: str) -> str:
        """Process a voice/text request safely and return TTS-ready Bahasa Melayu."""
        text = (user_text or "").strip()
        if not text:
            return ""

        # Singkatan khas Tuan: "t" sahaja bermaksud "Teruskan".
        if re.fullmatch(r"[tT][\s.!?]*", text):
            text = "teruskan"
            if not self._pending_confirmation_cmd:
                last = next(
                    (turn.get("user") for turn in reversed(self.history) if turn.get("user")),
                    "",
                )
                if last:
                    print(f"[Singkatan 't'] Teruskan tugasan lepas: {last[:70]}", flush=True)
                    text = last
                else:
                    return "Baik Tuan, saya teruskan. Sila beritahu tugasan yang Tuan mahu saya sambung."

        if self._pending_confirmation_cmd:
            pending = self._pending_confirmation_cmd
            normalized = text.lower().strip(" .,!?")
            if CONFIRM_NO.match(normalized):
                self._pending_confirmation_cmd = None
                return "Baik Tuan, tindakan dibatalkan demi keselamatan."
            if CONFIRM_YES.match(normalized) or "pasti" in normalized:
                self._pending_confirmation_cmd = None
                return self._execute_interpreter(pending)
            return "Sila sebut 'teruskan' untuk sahkan, atau 'batalkan' untuk hentikan."

        if self.settings.require_destructive_confirmation and (DESTRUCTIVE_HINTS.search(text) or ROLLBACK_HINTS.search(text)):
            self._pending_confirmation_cmd = text
            return "Anda pasti mahu saya padam, ubah, atau pulihkan fail/tetapan penting ini, Tuan?"

        # Mod eksplisit mengatasi semua skill dan laluan lalai. Contoh:
        # "Guna Playwright: ...", "Guna GUI: next slide", "Guna skill: ...".
        explicit = extract_explicit_mode(text)
        if explicit is not None:
            if explicit.name == "gui":
                if not explicit.payload:
                    return "Mod GUI perlukan tindakan. Contoh: 'Guna GUI: scroll bawah'. Tindakan dibenarkan: " + describe_allowed_actions() + "."
                gui_reply = handle_gui_command(explicit.payload)
                if gui_reply is None:
                    return "Arahan mod GUI tidak disokong. Tindakan dibenarkan: " + describe_allowed_actions() + "."
                cleaned = clean_text_for_tts(gui_reply)
                self.memory.record_turn(text, cleaned)
                return cleaned
            if explicit.name == "playwright":
                return self._run_playwright_task(text, explicit.payload)
            if explicit.name == "skill":
                return self._run_skill_task(text, explicit.payload)

        # Kawalan GUI terhad: deterministik, tiada panggilan model dan tiada klik bebas.
        gui_reply = handle_gui_command(text)
        if gui_reply is not None:
            cleaned = clean_text_for_tts(gui_reply)
            self.memory.record_turn(text, cleaned)
            return cleaned

        shortcut_reply = self._handle_memory_or_shortcut(text)
        if shortcut_reply is not None:
            cleaned = clean_text_for_tts(shortcut_reply)
            self.memory.record_turn(text, cleaned)
            return cleaned

        route = classify_task_route(text)
        if route == "playwright":
            # Skill yang benar-benar padan YAKIN masih menang untuk arahan
            # berulang yang sudah dilatih. Fallback Playwright hanya untuk
            # tugasan web baharu/umum yang tiada skill sepadan.
            if find_confident_skill(text, self.settings.memory_root / "skills") is not None:
                return self._execute_interpreter(text, route="skill")
            return self._run_playwright_task(text, text)
        if route == "heavy":
            res = self.bridge.send_to_antigravity(text)
            if not res.ok and _agy_unavailable(res):
                print(f"[Antigravity tidak tersedia: {res.detail}] Beralih ke DeepSeek...", flush=True)
                fallback = self._execute_interpreter(text)
                self.memory.record_turn(text, fallback)
                return fallback
            cleaned = clean_text_for_tts(res.message)
            self.memory.record_turn(text, cleaned)
            return cleaned

        return self._execute_interpreter(text)

    def _run_playwright_task(self, original_text: str, payload: str) -> str:
        """Hantar tugasan web baharu ke laluan Playwright (agy MCP), bukan skrip custom."""
        command = (payload or "").strip()
        if not command:
            return (
                "Sila nyatakan tugasan web selepas 'Guna Playwright:'. "
                "Contoh: 'Guna Playwright: buka Shopee, baca komen dan tambah produk ke troli'."
            )
        res = self.bridge.send_playwright_task(command)
        if not res.ok and _agy_unavailable(res):
            print(f"[Playwright/agy tidak tersedia: {res.detail}] Beralih ke DeepSeek...", flush=True)
            fallback = self._execute_interpreter(command, route="playwright")
            self.memory.record_turn(original_text, fallback)
            return fallback
        cleaned = clean_text_for_tts(res.message)
        self.memory.record_turn(original_text, cleaned)
        return cleaned

    def _run_skill_task(self, original_text: str, payload: str) -> str:
        """Mod 'Guna skill:' — hanya skill tersimpan yang padan yakin."""
        command = (payload or "").strip()
        if not command:
            return (
                "Sila nyatakan skill yang mahu digunakan selepas 'Guna skill:'. "
                "Contoh: 'Guna skill: buka Gemini'."
            )
        skills_dir = self.settings.memory_root / "skills"
        if find_confident_skill(command, skills_dir) is None:
            return (
                "Maaf Tuan, tiada skill yang padan dengan yakin untuk permintaan itu. "
                "Sebut 'senarai skill' untuk melihat nama skill, atau guna 'Guna Playwright:' untuk tugasan web baharu."
            )
        shortcut_reply = self._handle_memory_or_shortcut(command)
        if shortcut_reply is not None:
            cleaned = clean_text_for_tts(shortcut_reply)
            self.memory.record_turn(original_text, cleaned)
            return cleaned
        return self._execute_interpreter(command, route="skill")

    def _execute_interpreter(self, command: str, route: str = "auto") -> str:
        if any(p in command.lower() for p in ("rollback perubahan", "undo perubahan", "pulih checkpoint")):
            _ok, msg = rollback_last_checkpoint(self.settings.workspace_root, BASE_DIR)
            return clean_text_for_tts(msg)
        if not self.settings.deepseek_api_key:
            return "Kunci API DeepSeek belum diisi dalam fail dot env, Tuan."

        try:
            with self._exec_lock:
                interp = self._get_interpreter()
                skills_dir = self.settings.memory_root / "skills"
                if route == "playwright":
                    # Laluan sandaran jika agy tiada: tetap arahkan OI kepada Playwright,
                    # bukan skrip launcher/custom skill yang lama.
                    preamble = (
                        "[MOD PLAYWRIGHT — WAJIB]\nGunakan Playwright Python (DOM/selector) untuk tugasan web ini. "
                        "JANGAN guna skrip launcher atau skill custom lama. Jika CAPTCHA, OTP, log masuk atau "
                        "pembayaran memerlukan manusia, berhenti dan beritahu Tuan. Jangan buat pembayaran tanpa kebenaran.\n\n"
                    )
                    full_cmd = preamble + f"[Arahan Tuan]\n{command}"
                else:
                    skill_ctx = load_confident_skills(command, skills_dir, max_chars=2400)
                    if skill_ctx:
                        preamble = (
                            "ARAHAN WAJIB: HANYA skill yang padan yakin di bawah MESTI DIIKUT SEPENUHNYA.\n"
                            "- Guna langkah, laluan fail, URL, dan nama aplikasi TEPAT seperti dalam skill.\n"
                            "- JANGAN reka langkah sendiri dan JANGAN guna lalai lain.\n"
                            "- Jika skill menyebut aplikasi desktop (.exe / shell:AppsFolder), buka aplikasi itu "
                            "dan BUKAN laman web.\n\n"
                        )
                        full_cmd = f"[Rujukan Skill]\n{preamble}{skill_ctx}\n\n[Arahan Tuan]\n{command}"
                    elif route == "skill":
                        return "Maaf Tuan, tiada skill yang padan dengan yakin untuk permintaan itu."
                    else:
                        preamble = (
                            "[MOD TUGASAN UMUM]\nTiada skill khusus yang padan yakin untuk permintaan ini. "
                            "JANGAN paksa guna skrip atau skill custom lama sebagai jalan pintas. "
                            "Untuk tugasan web, gunakan Playwright; untuk kawalan GUI asas, guna tindakan GUI tersenarai. "
                            "Jika perlu kod, tulis penyelesaian baharu yang minimum dan terus kepada tujuan.\n\n"
                        )
                        full_cmd = preamble + f"[Arahan Tuan]\n{command}"
                raw = interp.chat(full_cmd, display=False, stream=False)
                spoken = clean_text_for_tts(self._extract_reply_text(raw))
                if not spoken:
                    spoken = "Maaf Tuan, tugasan tidak memulangkan sebarang hasil atau pengesahan daripada sistem."
                self.history.append({"user": command, "assistant": spoken})
                self._trim_history(interp)
            self.memory.record_turn(command, spoken)
            maybe_auto_save_skill(self.settings.memory_root / "skills", command, spoken, source="brain")
            return spoken
        except Exception as exc:
            return clean_text_for_tts(f"Maaf Tuan, berlaku ralat teknikal: {exc}")
