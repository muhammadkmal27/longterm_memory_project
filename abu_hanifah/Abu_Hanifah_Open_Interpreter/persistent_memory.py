"""Persistent memory integration linking Open Interpreter with Otak Abu Hanifah."""

from datetime import datetime, timedelta, timezone
from pathlib import Path
import json
import re

MYT = timezone(timedelta(hours=8))
SECRET_PATTERN = re.compile(r"(sk-[A-Za-z0-9_\-]{12,}|AIza[0-9A-Za-z\-_]{20,})")

CORE_MEMORY_FILES = (
    ("Master Memory", "master-memory.md", 35),
    ("Identity Core", "identity/identity-core.md", 45),
    ("User Preferences", "relationship/user-preferences.md", 55),
    ("Project List", "projects/project-list.md", 30),
    ("Current Session", "session/current-session.md", 45),
)


def sanitize_memory_text(text: str) -> str:
    """Redact accidental API keys before writing anything into persistent memory."""
    cleaned = SECRET_PATTERN.sub("[REDACTED_SECRET]", text or "")
    return cleaned.strip()


class MemoryManager:
    """Reads and updates Otak Abu Hanifah markdown files and local JSON memory."""

    def __init__(self, memory_root: Path, local_store_path: Path) -> None:
        self.memory_root = Path(memory_root)
        self.local_store_path = Path(local_store_path)
        self.session_file = self.memory_root / "session" / "current-session.md"

    def _read_excerpt(self, relative_path: str, max_lines: int) -> str:
        target = self.memory_root / relative_path
        if not target.exists():
            return ""
        try:
            lines = [ln for ln in target.read_text(encoding="utf-8", errors="replace").splitlines() if "Masuk Mod Standby" not in ln]
            excerpt = "\n".join(lines[:max_lines]).strip()
            return sanitize_memory_text(excerpt)
        except OSError:
            return ""

    def load_local_store(self) -> dict:
        """Load structured local voice assistant memories and session logs."""
        if not self.local_store_path.exists():
            return {"facts": [], "recent_turns": [], "session_summaries": []}
        try:
            data = json.loads(self.local_store_path.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                data.setdefault("facts", [])
                data.setdefault("recent_turns", [])
                data.setdefault("session_summaries", [])
                return data
        except (OSError, json.JSONDecodeError):
            pass
        return {"facts": [], "recent_turns": [], "session_summaries": []}

    def _save_local_store(self, data: dict) -> None:
        self.local_store_path.parent.mkdir(parents=True, exist_ok=True)
        self.local_store_path.write_text(
            json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8"
        )

    def load_memory_context(self) -> str:
        """Combine recent voice facts, learned skills, and Otak Abu Hanifah core files."""
        sections: list[str] = []
        store = self.load_local_store()
        recent_facts = store.get("facts", [])[-8:]
        if recent_facts:
            fact_lines = [
                f"- ({item.get('timestamp', '')[:16]}) {item.get('note', '')}"
                for item in recent_facts
                if item.get("note")
            ]
            if fact_lines:
                sections.append("[Memori Suara Terkini]\n" + "\n".join(fact_lines))

        from skill_learner import build_skill_catalogue, load_learned_skill_summary

        # Katalog tajuk ringkas sahaja. Kandungan penuh skill hanya disuntik
        # oleh skill_learner.find_confident_skill apabila padanan benar-benar
        # yakin, supaya skrip custom lama tidak mengganggu tugasan baharu.
        catalogue = build_skill_catalogue(self.memory_root / "skills")
        if catalogue:
            sections.append(
                "[Katalog Skill Abu Hanifah — rujukan nama sahaja; guna hanya jika benar-benar padan]\n"
                + catalogue
            )

        learned = load_learned_skill_summary(self.memory_root / "skills")
        if learned:
            sections.append("[Ilmu & Skill Dipelajari]\n" + learned)

        summaries = store.get("session_summaries", [])[-3:]
        if summaries:
            sum_lines = [
                f"- ({item.get('timestamp', '')[:16]}) {item.get('summary', '')}"
                for item in summaries
                if item.get("summary") and "Masuk Mod Standby" not in item.get("summary", "")
            ]
            if sum_lines:
                sections.append("[Ringkasan Sesi Terdahulu]\n" + "\n".join(sum_lines))

        for label, rel_path, max_lines in CORE_MEMORY_FILES:
            excerpt = self._read_excerpt(rel_path, max_lines)
            if excerpt:
                sections.append(f"[{label}]\n{excerpt}")

        return "\n\n".join(sections)

    def save_fact(self, note: str, category: str = "voice_note") -> str:
        """Persist a note as a PERMANENT skill file (facts are only a rolling log).

        Skill files live in `skills/learned-*.md` with no cap and no auto-deletion,
        so nothing is silently lost after 50 entries.
        """
        safe_note = sanitize_memory_text(note)
        if not safe_note:
            return "Tiada isi memori untuk disimpan, Tuan."

        from skill_learner import save_learned_skill

        _ok, skill_msg = save_learned_skill(
            self.memory_root / "skills", safe_note, safe_note
        )

        now = datetime.now(MYT).isoformat(timespec="seconds")
        store = self.load_local_store()
        store["facts"].append({"timestamp": now, "category": category, "note": safe_note})
        store["facts"] = store["facts"][-50:]
        self._save_local_store(store)
        self._append_to_current_session(f"[{now[:16]}] ({category}) {safe_note}")
        return skill_msg if skill_msg.startswith("Baik Tuan, skill baharu") else f"Baik Tuan, saya dah simpan ke memori kekal Abu Hanifah: {safe_note}."

    def record_turn(self, user_text: str, assistant_reply: str) -> None:
        """Record condensed Q&A turn in local persistent store."""
        safe_user = sanitize_memory_text(user_text)[:300]
        safe_reply = sanitize_memory_text(assistant_reply)[:400]
        if not safe_user and not safe_reply:
            return
        store = self.load_local_store()
        store["recent_turns"].append(
            {
                "timestamp": datetime.now(MYT).isoformat(timespec="seconds"),
                "user": safe_user,
                "assistant": safe_reply,
            }
        )
        store["recent_turns"] = store["recent_turns"][-20:]
        self._save_local_store(store)

    def save_session_summary(self, summary: str) -> str:
        """Store end-of-session summary in local store and Otak Abu Hanifah session RAM."""
        safe_summary = sanitize_memory_text(summary)
        if not safe_summary:
            return "Sesi ditutup tanpa ringkasan tambahan."
        if "Masuk Mod Standby" in safe_summary:
            return "Mod Standby diaktifkan."
        now = datetime.now(MYT).isoformat(timespec="seconds")
        store = self.load_local_store()
        store["session_summaries"].append({"timestamp": now, "summary": safe_summary})
        store["session_summaries"] = store["session_summaries"][-15:]
        self._save_local_store(store)
        self._append_to_current_session(f"[{now[:16]}] [Ringkasan Suara] {safe_summary}")
        return "Memori sesi sudah disimpan ke Otak Abu Hanifah."

    def _append_to_current_session(self, entry_line: str) -> None:
        """Insert a dated voice-memory bullet cleanly at top of current-session.md."""
        header = "## 🎙️ Memori Pembantu Suara (Open Interpreter)"
        bullet = f"- {entry_line}"
        try:
            self.session_file.parent.mkdir(parents=True, exist_ok=True)
            if not self.session_file.exists():
                self.session_file.write_text(f"{header}\n{bullet}\n", encoding="utf-8")
                return

            content = self.session_file.read_text(encoding="utf-8", errors="replace")
            if header in content:
                updated = content.replace(header, f"{header}\n{bullet}", 1)
            else:
                lines = content.splitlines()
                insert_at = 2 if len(lines) >= 2 and lines[0].startswith("#") else 0
                block = ["", header, bullet, ""]
                lines = lines[:insert_at] + block + lines[insert_at:]
                updated = "\n".join(lines) + "\n"
            self.session_file.write_text(updated, encoding="utf-8")
        except OSError:
            pass

    def build_startup_briefing(self) -> str:
        """Return a short Bahasa Melayu confirmation that persistent memory is loaded."""
        store = self.load_local_store()
        fact_count = len(store.get("facts", []))
        has_master = (self.memory_root / "master-memory.md").exists()
        if has_master:
            return (
                f"Otak Abu Hanifah sedia dan memori kekal aktif dengan {fact_count} "
                "catatan suara tersimpan."
            )
        return "Pembantu suara sedia, namun fail master memori belum dijumpai."
