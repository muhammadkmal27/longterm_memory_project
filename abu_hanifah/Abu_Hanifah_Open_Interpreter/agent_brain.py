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
from skill_learner import list_skills, load_relevant_skills, maybe_auto_save_skill, save_learned_skill
from task_router import classify_task_complexity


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

        if any(p in lower for p in ("ingat ni", "simpan memori", "rekod memori")):
            note = re.sub(
                r"^(tolong\s+)?(ingat\s+ni|simpan\s+memori|rekod\s+memori)[:,\s]*",
                "",
                text,
                flags=re.IGNORECASE,
            ).strip()
            reply = self.memory.save_fact(note or text)
            self.refresh_instructions()
            return reply

        if any(p in lower for p in ("apa yang awak ingat", "semak memori", "status memori")):
            return self.memory.build_startup_briefing()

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

        skills_dir = self.settings.memory_root / "skills"
        if any(p in lower for p in ("senarai skill", "apa skill yang ada", "semak skill")):
            names = list_skills(skills_dir)
            return f"Skill sedia ada: {', '.join(names)}." if names else "Belum ada skill direkodkan."

        if any(p in lower for p in ("simpan skill", "rekod skill", "ajar skill")):
            body = re.sub(r"^(?:tolong\s+)?(?:simpan|rekod|ajar)\s+skill[:,\s]*", "", text, flags=re.I).strip()
            title, _, steps = body.partition(":")
            _ok, msg = save_learned_skill(skills_dir, title.strip(), steps.strip() or title.strip())
            return msg

        if any(p in lower for p in ("rollback perubahan", "undo perubahan", "pulih checkpoint")):
            _ok, msg = rollback_last_checkpoint(self.settings.workspace_root, BASE_DIR)
            return msg

        return None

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

        shortcut_reply = self._handle_memory_or_shortcut(text)
        if shortcut_reply is not None:
            cleaned = clean_text_for_tts(shortcut_reply)
            self.memory.record_turn(text, cleaned)
            return cleaned

        if classify_task_complexity(text) == "heavy":
            res = self.bridge.send_to_antigravity(text)
            cleaned = clean_text_for_tts(res.message)
            self.memory.record_turn(text, cleaned)
            return cleaned

        return self._execute_interpreter(text)

    def _execute_interpreter(self, command: str) -> str:
        if any(p in command.lower() for p in ("rollback perubahan", "undo perubahan", "pulih checkpoint")):
            _ok, msg = rollback_last_checkpoint(self.settings.workspace_root, BASE_DIR)
            return clean_text_for_tts(msg)
        if not self.settings.deepseek_api_key:
            return "Kunci API DeepSeek belum diisi dalam fail dot env, Tuan."

        try:
            with self._exec_lock:
                interp = self._get_interpreter()
                skill_ctx = load_relevant_skills(command, self.settings.memory_root / "skills", max_chars=900)
                full_cmd = f"[Rujukan Skill]\n{skill_ctx}\n\n[Arahan Tuan]\n{command}" if skill_ctx else command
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
