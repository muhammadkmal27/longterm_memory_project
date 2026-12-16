"""Antigravity Bridge: routes heavy tasks to `agy` CLI + Playwright MCP & fast local launchers."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import re
import shutil

from agy_runner import find_agy_executable, get_agy_usage_summary, run_agy_cli
from checkpoint_manager import create_checkpoint
from playwright_launcher import (
    DEFAULT_CDP_PORT,
    DEFAULT_SAHAM_URL,
    detect_playwright_launch,
    extract_playwright_url,
    is_cdp_open,
    is_profile_locked,
    resolve_project_python,
    spawn_detached_process,
)
from skill_learner import list_skills, load_confident_skills, maybe_auto_save_skill

DEFAULT_THREADS_CDP_PORT = 9223
_QUOTA_RE = re.compile(r"\b(?:kredit|token|kuota|quota|limit|usage)\b.*\b(?:antigravity|anti\s*gravity|agy)\b|\b(?:antigravity|anti\s*gravity|agy)\b.*\b(?:kredit|token|kuota|quota|limit|baki|usage)\b", re.I)
_THREADS_CAMPAIGN_RE = re.compile(r"\b(?:kempen|jadual|auto|setiap\s+jam|iklan|post|hantar)\b.*\bthreads\b|\bthreads\b.*\b(?:kempen|iklan|variasi|post)\b", re.I)
_CODE_EDIT_RE = re.compile(r"\b(?:baiki|betulkan|fix|ubah|edit|tulis|cipta|bina|refactor|padam|modul|skrip|kod)\b", re.I)


@dataclass(frozen=True)
class BridgeResult:
    """Standardized outcome from Antigravity CLI or local launcher actions."""

    ok: bool
    message: str
    detail: str = ""


class AntigravityBridge:
    """Connects voice/text tasks to `agy` CLI (user account) and Tuan's local systems."""

    detect_playwright_launch = staticmethod(detect_playwright_launch)
    extract_playwright_url = staticmethod(extract_playwright_url)

    def __init__(self, memory_root: Path, workspace_root: Path, agy_model: str = "", agy_timeout: int = 180) -> None:
        self.memory_root = Path(memory_root)
        self.workspace_root = Path(workspace_root)
        self.saham_dir = self.memory_root / "Abu_Hanifah_Saham"
        self.auto_dir = self.memory_root / "Abu_Hanifah_Automatic"
        self.skills_dir = self.memory_root / "skills"
        self.agy_model = agy_model
        self.agy_timeout = agy_timeout

    def check_capabilities(self) -> dict[str, str]:
        """Inspect available Antigravity CLI (`agy`), Playwright MCP, skills, and project folders."""
        return {
            "agy_cli": find_agy_executable() or "tiada di PATH",
            "playwright_mcp": "sedia (npx)" if shutil.which("npx") else "tiada npx",
            "skills_count": str(len(list_skills(self.skills_dir))),
            "saham_dir": "ada" if self.saham_dir.exists() else "tiada",
            "auto_dir": "ada" if self.auto_dir.exists() else "tiada",
        }

    def check_quota_status(self) -> BridgeResult:
        """Read live Antigravity quota/token limits quickly via `agy usage`."""
        ok, msg = get_agy_usage_summary()
        return BridgeResult(ok, msg, detail="AGY_USAGE" if ok else "AGY_USAGE_ERR")

    def detect_fast_threads_key(self, text: str) -> str | None:
        """Match built-in Threads marketing scripts before spawning heavy LLM turns."""
        low = (text or "").lower()
        if any(w in low for w in ("komen", "comment", "balas", "reply", "edit", "ubah", "baiki", "kod", "code", "baca")):
            return None
        if not _THREADS_CAMPAIGN_RE.search(low):
            return None
        if any(w in low for w in ("kempen", "jadual", "setiap jam", "berterusan", "automasi")):
            return "threads_campaign"
        if "variasi 1" in low or "variasi satu" in low:
            return "threads_v1"
        return "threads_v2"

    def _build_heavy_prompt(self, prompt: str, include_skills: bool = True) -> str:
        # Hanya skill yang padan YAKIN disuntik. Padanan longgar boleh memaksa
        # skrip lama ke atas tugasan web baharu.
        skill_ctx = load_confident_skills(prompt, self.skills_dir) if include_skills else ""
        base = (
            "Anda ialah Abu Hanifah (Antigravity CLI) di workspace Tuan. Jawab ringkas dalam Bahasa Melayu Malaysia "
            "tanpa Markdown berat untuk keselesaan suara, patuhi had <250 baris setiap fail & peraturan keselamatan. "
            f"Lokasi memori/projek utama: {self.memory_root}."
        )
        if skill_ctx:
            base += f"\n\nSkill berkaitan yang telah dipelajari:\n{skill_ctx}"
        return f"{base}\n\nARAHAN TUAN:\n{prompt}"

    def send_to_antigravity(self, instruction: str, conversation_id: str | None = None) -> BridgeResult:
        """Route instant quota/Threads/Playwright tasks directly, and heavy tasks to `agy -p`."""
        prompt = (instruction or "").strip()
        if not prompt:
            return BridgeResult(False, "Arahan untuk Antigravity kosong, Tuan.")

        if _QUOTA_RE.search(prompt):
            return self.check_quota_status()

        playwright_key = self.detect_playwright_launch(prompt)
        if playwright_key:
            url = self.extract_playwright_url(prompt)
            return self.launch_local_system(playwright_key, target_url=url) if url else self.launch_local_system(playwright_key)

        threads_key = self.detect_fast_threads_key(prompt)
        if threads_key:
            return self.launch_local_system(threads_key)

        cp_base = self.memory_root / "Abu_Hanifah_Open_Interpreter"
        if self.memory_root.exists() and _CODE_EDIT_RE.search(prompt):
            try:
                create_checkpoint(self.memory_root, cp_base if cp_base.exists() else self.memory_root, label=prompt[:40])
            except OSError:
                pass

        if not find_agy_executable():
            return BridgeResult(
                False,
                "Antigravity CLI (agy) belum dijumpai pada komputer ini, Tuan. Sila pasang dan log masuk `agy` sekali.",
                detail="AGY_NOT_FOUND",
            )

        full_prompt = self._build_heavy_prompt(prompt)
        ok, msg, detail = run_agy_cli(
            full_prompt,
            self.workspace_root,
            model=self.agy_model,
            timeout_seconds=self.agy_timeout,
            conversation_id=conversation_id,
            extra_dirs=[self.saham_dir, self.auto_dir, self.memory_root],
            skip_permissions=True,
        )
        if ok:
            maybe_auto_save_skill(self.skills_dir, prompt, msg, source="agy")
        return BridgeResult(ok, msg, detail=detail)

    def send_playwright_task(self, instruction: str, conversation_id: str | None = None) -> BridgeResult:
        """Hantar tugasan web terus ke agy dengan Playwright sebagai alat utama.

        Laluan ini tidak melalui pengesan pelayar Playwright biasa (yang hanya
        membuka profil Chrome) dan tidak memberi skrip custom lama keutamaan.
        """
        prompt = (instruction or "").strip()
        if not prompt:
            return BridgeResult(False, "Arahan Playwright kosong, Tuan.")
        if not find_agy_executable():
            return BridgeResult(
                False,
                "Antigravity CLI (agy) belum dijumpai pada komputer ini, Tuan. Sila pasang dan log masuk `agy` sekali.",
                detail="AGY_NOT_FOUND",
            )
        header = (
            "[MOD PLAYWRIGHT — WAJIB GUNA PLAYWRIGHT]\n"
            "Selesaikan tugasan web ini menggunakan Playwright (Playwright MCP jika tersedia, atau Playwright Python). "
            "Utamakan DOM, peranan aksesibiliti, teks dan selector yang stabil; gunakan tangkapan skrin hanya bila perlu. "
            "JANGAN tukar kepada skrip launcher custom, skill lain, atau aplikasi lain. "
            "Jika CAPTCHA, OTP, log masuk atau pembayaran memerlukan manusia, berhenti dan beritahu Tuan. "
            "Jangan buat pembayaran tanpa kebenaran.\n\n"
        )
        full_prompt = header + self._build_heavy_prompt(prompt, include_skills=False)
        ok, msg, detail = run_agy_cli(
            full_prompt,
            self.workspace_root,
            model=self.agy_model,
            timeout_seconds=self.agy_timeout,
            conversation_id=conversation_id,
            extra_dirs=[self.saham_dir, self.auto_dir, self.memory_root],
            skip_permissions=True,
        )
        if ok:
            maybe_auto_save_skill(self.skills_dir, prompt, msg, source="agy")
        return BridgeResult(ok, msg, detail=detail)

    def _is_profile_locked(self, profile_dir: Path | None = None) -> bool:
        return is_profile_locked(profile_dir or (self.saham_dir / "browser_profile"))

    def _build_system_specs(self) -> list[tuple[frozenset[str], Path, Path, list[str], str, Path | None, int | None]]:
        saham_lock = self.saham_dir / "browser_profile"
        auto_lock = self.auto_dir / "threads_profile"
        return [
            (frozenset({"saham_monitor", "monitor_saham", "saham"}), self.saham_dir, self.saham_dir / "main.py", ["--monitor"], "pemantau saham BBMTF", None, None),
            (frozenset({"saham_scan", "scan_saham"}), self.saham_dir, self.saham_dir / "scan_rolling_pure_bb.py", ["--auto-add"], "pengimbas kaunter saham", None, None),
            (frozenset({"threads_campaign", "kempen_threads"}), self.auto_dir, self.auto_dir / "main.py", ["--start"], "kempen iklan Threads setiap 1 jam", auto_lock, None),
            (frozenset({"threads_v1"}), self.auto_dir, self.auto_dir / "main.py", ["--post-now", "--variation", "1"], "automasi Threads Variasi Satu", auto_lock, None),
            (frozenset({"threads_v2", "threads", "iklan_threads"}), self.auto_dir, self.auto_dir / "main.py", ["--post-now", "--variation", "2"], "automasi Threads Variasi Dua", auto_lock, None),
            (frozenset({"playwright_threads", "threads_browser", "browser_threads"}), self.auto_dir, self.auto_dir / "buka_browser_threads.py", [], "pelayar Chrome Playwright Threads", auto_lock, DEFAULT_THREADS_CDP_PORT),
            (frozenset({"playwright_saham", "playwright", "browser_playwright", "playwright_antigravity", "browser_klse", "browser_login"}), self.saham_dir, self.saham_dir / "buka_browser_login.py", [], "pelayar Chrome Playwright", saham_lock, DEFAULT_CDP_PORT),
            (frozenset({"playwright_tv", "tradingview", "playwright_tradingview"}), self.saham_dir, self.saham_dir / "buka_tradingview_login.py", [], "pelayar Chrome Playwright TradingView", saham_lock, DEFAULT_CDP_PORT),
        ]

    def launch_local_system(self, system_key: str, target_url: str | None = None) -> BridgeResult:
        """Start approved local systems or open/reuse persistent Chrome Playwright via CDP."""
        key = system_key.strip().lower()
        match = next((s for s in self._build_system_specs() if key in s[0]), None)
        if match is None:
            return BridgeResult(False, f"Sistem tempatan '{system_key}' belum didaftarkan.")
        _aliases, cwd, script, args, label, lock_dir, cdp_port = match
        if not script.exists():
            return BridgeResult(False, f"Skrip {label} tak dijumpai.")

        cdp_active = cdp_port is not None and is_cdp_open(cdp_port)
        if lock_dir is not None and not cdp_active and self._is_profile_locked(lock_dir):
            port_hint = cdp_port or DEFAULT_CDP_PORT
            return BridgeResult(
                False,
                f"Profil Chrome {label} masih dikunci oleh tetingkap lama tanpa port CDP {port_hint}, Tuan. "
                "Tutup tetingkap Playwright lama itu sekali supaya saya boleh buka semula dengan kawalan penuh.",
                detail="PROFILE_LOCKED",
            )

        launch_args = list(args)
        if key in {"playwright_saham", "playwright", "browser_playwright", "playwright_antigravity", "browser_klse"}:
            url_to_open = target_url or (None if cdp_active else DEFAULT_SAHAM_URL)
            if url_to_open:
                launch_args.extend(["--url", url_to_open])
        elif key in {"playwright_threads", "threads_browser", "browser_threads"} and target_url:
            launch_args.extend(["--url", target_url])

        cmd = [resolve_project_python(cwd), "-u", str(script), *launch_args]
        ok, msg, detail = spawn_detached_process(cmd, cwd, label, reuse_cdp=cdp_active)
        return BridgeResult(ok, msg, detail=detail)

    def read_watchlist_summary(self, max_lines: int = 12) -> BridgeResult:
        """Read top lines of watchlist_harian.md without modifying live files."""
        target = self.saham_dir / "watchlist_harian.md"
        if not target.exists():
            return BridgeResult(False, "Fail watchlist harian belum wujud.")
        try:
            lines = [ln.strip() for ln in target.read_text(encoding="utf-8", errors="replace").splitlines() if ln.strip()]
            return BridgeResult(True, " ".join(lines[:max_lines]))
        except OSError as exc:
            return BridgeResult(False, "Gagal membaca watchlist harian.", detail=str(exc))
