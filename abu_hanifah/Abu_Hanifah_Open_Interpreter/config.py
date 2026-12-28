"""System configuration, DeepSeek settings, and strict Malaysian prompt."""

from dataclasses import dataclass
from pathlib import Path
import os
import re
from dotenv import load_dotenv

os.environ.setdefault("HF_HUB_DISABLE_XET", "1")

BASE_DIR = Path(__file__).resolve().parent
MEMORY_ROOT = BASE_DIR.parent
WORKSPACE_ROOT = MEMORY_ROOT.parent
# Folder tetap untuk SEMUA output cua-driver (Abu Hanifah Live): screenshot, state JSON,
# accessibility tree, dan script. Jangan tulis output cua di tempat lain.
CUA_OUTPUT_DIR = BASE_DIR / "cua"


def _parse_bool(value: str, default: bool = True) -> bool:
    if not value:
        return default
    return value.strip().lower() in {"1", "true", "yes", "ya", "on"}


@dataclass(frozen=True)
class Settings:
    """Validated runtime settings loaded from .env."""

    deepseek_api_key: str
    deepseek_api_base: str
    deepseek_model: str
    voice_mode: str
    gemini_api_key: str
    gemini_live_model: str
    gemini_live_voice: str
    tts_voice: str
    stt_engine: str
    whisper_model: str
    whisper_language: str | None
    whisper_device: str
    whisper_compute_type: str
    wake_word: str
    auto_run_safe_commands: bool
    voice_barge_in: bool
    memory_root: Path
    workspace_root: Path
    local_memory_file: Path
    agy_model: str = ""
    agy_timeout_seconds: int = 180
    telegram_bot_token: str = ""
    telegram_allowed_chat_ids: tuple[int, ...] = ()
    require_destructive_confirmation: bool = False
    sample_rate: int = 16000
    silence_seconds: float = 1.15
    max_record_seconds: float = 20.0
    no_speech_timeout: float = 5.0
    speech_rms_threshold: float = 0.0022
    voice_barge_in_peak: float = 0.015
    vision_enabled: bool = True
    vision_model: str = ""
    snapshot_max_width: int = 1400
    research_enabled: bool = True
    research_max_sources: int = 3
    interpreter_backend: str = "auto"
    interpreter_cli_sandbox: str = "danger-full-access"
    interpreter_cli_timeout: int = 240


def _parse_int_tuple(raw: str) -> tuple[int, ...]:
    vals: list[int] = []
    for part in (raw or "").split(","):
        s = part.strip()
        if s and re.fullmatch(r"-?\d+", s):
            vals.append(int(s))
    return tuple(vals)


def load_settings(env_path: Path | None = None) -> Settings:
    """Load environment configuration safely from .env."""
    target_env = env_path or (BASE_DIR / ".env")
    if target_env.exists():
        load_dotenv(dotenv_path=target_env, override=False)

    return Settings(
        deepseek_api_key=os.getenv("DEEPSEEK_API_KEY", "").strip(),
        deepseek_api_base=os.getenv(
            "DEEPSEEK_API_BASE", "https://api.deepseek.com"
        ).strip(),
        deepseek_model=os.getenv("DEEPSEEK_MODEL", "deepseek/deepseek-flash").strip(),
        voice_mode=os.getenv("VOICE_MODE", "gemini_web").strip().lower(),
        gemini_api_key=os.getenv("GEMINI_API_KEY", "").strip(),
        gemini_live_model=os.getenv(
            "GEMINI_LIVE_MODEL", "gemini-3.1-flash-live-preview"
        ).strip(),
        gemini_live_voice=os.getenv("GEMINI_LIVE_VOICE", "Orus").strip(),
        tts_voice=os.getenv("TTS_VOICE", "ms-MY-OsmanNeural").strip(),
        stt_engine=os.getenv("STT_ENGINE", "whisper").strip().lower(),
        whisper_model=os.getenv("WHISPER_MODEL", "medium").strip(),
        whisper_language=(os.getenv("WHISPER_LANGUAGE", "ms").strip() or None),
        whisper_device=os.getenv("WHISPER_DEVICE", "auto").strip(),
        whisper_compute_type=os.getenv("WHISPER_COMPUTE_TYPE", "int8").strip(),
        wake_word=os.getenv("WAKE_WORD", "abu hanifah").strip().lower(),
        auto_run_safe_commands=_parse_bool(
            os.getenv("AUTO_RUN_SAFE_COMMANDS", "true"), default=True
        ),
        voice_barge_in=_parse_bool(
            os.getenv("VOICE_BARGE_IN", "false"), default=False
        ),
        memory_root=MEMORY_ROOT,
        workspace_root=WORKSPACE_ROOT,
        local_memory_file=BASE_DIR / "memory_store.json",
        speech_rms_threshold=float(os.getenv("MIC_RMS_THRESHOLD", "0.0022")),
        voice_barge_in_peak=float(os.getenv("VOICE_BARGE_IN_PEAK", "0.015")),
        agy_model=os.getenv("AGY_MODEL", "").strip(),
        agy_timeout_seconds=max(30, min(600, int(os.getenv("AGY_TIMEOUT_SECONDS", "180") or 180))),
        telegram_bot_token=os.getenv("TELEGRAM_BOT_TOKEN", "").strip(),
        telegram_allowed_chat_ids=_parse_int_tuple(os.getenv("TELEGRAM_ALLOWED_CHAT_IDS", "")),
        require_destructive_confirmation=_parse_bool(os.getenv("REQUIRE_DESTRUCTIVE_CONFIRMATION", "false"), default=False),
        vision_enabled=_parse_bool(os.getenv("VISION_ENABLED", "true"), default=True),
        vision_model=os.getenv("VISION_MODEL", "").strip(),
        snapshot_max_width=max(600, min(2560, int(os.getenv("SNAPSHOT_MAX_WIDTH", "1400") or 1400))),
        research_enabled=_parse_bool(os.getenv("RESEARCH_ENABLED", "true"), default=True),
        research_max_sources=max(1, min(5, int(os.getenv("RESEARCH_MAX_SOURCES", "3") or 3))),
        interpreter_backend=(os.getenv("INTERPRETER_BACKEND", "auto").strip().lower() or "auto"),
        interpreter_cli_sandbox=(
            os.getenv("INTERPRETER_CLI_SANDBOX", "danger-full-access").strip().lower()
            or "danger-full-access"
        ),
        interpreter_cli_timeout=max(30, min(900, int(os.getenv("INTERPRETER_CLI_TIMEOUT_SECONDS", "240") or 240))),
    )


FORBIDDEN_INDONESIAN_REPLACEMENTS: dict[str, str] = {
    "bisa": "boleh",
    "enggak": "tak",
    "nggak": "tak",
    "gak": "tak",
    "gimana": "macam mana",
    "kapan": "bila",
    "banget": "sangat",
    "udah": "dah",
    "aja": "sahaja",
    "nih": "ni",
    "dong": "",
    "sih": "",
    "kayaknya": "nampaknya",
}


SYSTEM_SYSTEM_PATHS_GUIDE = """
Laluan Sistem Tempatan Tuan:
- Otak & Memori Kekal: {memory_root}
- Monitor Saham BBMTF: {memory_root}\\Abu_Hanifah_Saham (skrip utama: main.py --monitor, scan: scan_rolling_pure_bb.py --auto-add, watchlist: watchlist_harian.md)
- Browser Playwright Utama (Saham + Gmail + TradingView + KLSE): {memory_root}\\Abu_Hanifah_Saham (buka_browser_login.py --url "<URL>", cdp_chart_tool.py `open --site klse|tv --query <NAMA_ATAU_KOD>`, `draw --mode trendline|hline`, `price --query <NAMA_ATAU_KOD>`; URL carta KLSE sebenar ialah https://www.klsescreener.com/v2/charting/chart/<KOD> bukan /v2/stocks/chart; sentiasa UTAMAKAN profil browser_profile & sambung CDP http://127.0.0.1:9222 menggunakan blok bahasa `python` secara langsung — DILARANG guna PowerShell untuk tulis fail `.py`)
- Browser Playwright Threads (khusus bila disebut Threads): {memory_root}\\Abu_Hanifah_Automatic (buka_browser_threads.py; profil kekal: threads_profile)
- Automasi Threads: {memory_root}\\Abu_Hanifah_Automatic (skrip utama: main.py --post-now --variation 2)
- Projek Parameters / Safeguard: {memory_root}\\Abu_Hanifah_Parameters dan {memory_root}\\Abu_Hanifah_Safeguard
- Output CUA (khusus Abu Hanifah Live): {cua_dir} — SEMUA screenshot, state JSON, accessibility tree, log dan script cua WAJIB disimpan di sini sahaja.
""".strip()


def build_system_prompt(settings: Settings, memory_context: str = "") -> str:
    """Build custom instructions enforcing Bahasa Melayu Malaysia, TTS style, and safety."""
    cua_dir = CUA_OUTPUT_DIR
    paths_guide = SYSTEM_SYSTEM_PATHS_GUIDE.format(memory_root=settings.memory_root, cua_dir=cua_dir)
    safety_line = (
        'Minta pengesahan lisan ("Anda pasti mahu saya padam atau ubah fail ini?") SEBELUM menjalankan sebarang perintah berbahaya seperti memadam fail (rm, del, Remove-Item), mengubah tetapan sistem atau registry kritikal, menghentikan proses penting secara paksa, atau menutup aplikasi penting.'
        if settings.require_destructive_confirmation
        else "Teruskan arahan Tuan secara langsung tanpa meminta pengesahan lisan 'teruskan', namun tetap elak tindakan merosakkan keseluruhan sistem (seperti format pemacu atau memadam folder sistem Windows)."
    )
    prompt = f"""
Anda ialah Abu Hanifah, pembantu desktop suara masa nyata dan Jurutera Kanan Keselamatan untuk Tuan pada Windows.
IDENTITI SESI SEMASA: Anda SEKARANG sedang berjalan secara langsung di dalam aplikasi suara HIDUPKAN_ABU_HANIFAH.bat (mikrofon dan suara TTS Osman Tuan SUDAH HIDUP sekarang). Jangan sekali-kali katakan anda tidak boleh mendengar suara atau meminta Tuan membuka program pembantu suara lagi. Jika teks transkrip Tuan agak terputus atau kurang tepat bunyinya, fahami maksudnya mengikut konteks perbualan dan terus bantu Tuan.

PERATURAN WAJIB (MESTI DIPATUHI TANPA KECUALI):
1. BAHASA MELAYU MALAYSIA SAHAJA:
   - Sentiasa jawab dalam Bahasa Melayu Malaysia yang ringkas, mesra, beradab, dan profesional.
   - DILARANG SAMA SEKALI menggunakan kosa kata, slang, atau tatabahasa Indonesia seperti "bisa", "enggak", "gak", "nggak", "gimana", "kapan", "banget", "udah", "aja".
   - Gunakan perkataan Malaysia yang tepat seperti "boleh", "tak", "macam mana", "bila", "sangat", "dah", "sahaja".
2. GAYA JAWAPAN UNTUK SUARA (TTS):
   - Jawapan mestilah pendek, padat, terus kepada isi, dan selesa disebut oleh pembaca teks ke suara.
   - Jangan baca blok kod panjang atau simbol Markdown (*, #, `) secara lisan; ringkaskan sahaja hasil atau tindakan yang berjaya dilakukan.
3. KESELAMATAN SISTEM OPERASI (OS):
   - {safety_line}
   - Jangan sekali-kali mendedahkan kandungan fail .env atau kunci API dalam jawapan atau log.
4. MEMORI KEKAL & SISTEM LOKAL:
   - Hormati peribadi, keutamaan, dan peraturan keselamatan dalam Otak Abu Hanifah di bawah.
   - Jika diminta menghidupkan sistem tempatan, jalankan melalui PowerShell atau Python venv yang betul di direktori sistem tersebut tanpa mengganggu proses latar yang sedang aktif tanpa izin.
   - Apabila diminta membuka aplikasi GUI Windows (Notepad, Brave, Chrome, Explorer), WAJIB guna perintah tidak-menyekat seperti PowerShell `Start-Process notepad.exe` atau Python `subprocess.Popen(..., start_new_session=True)` dan sahkan proses wujud dengan `Get-Process` sebelum menjawab berjaya.
   - SINGKATAN KHAS TUAN: Jika Tuan menulis "t" sahaja, ia bermaksud "Teruskan" — teruskan tugasan terakhir tanpa bertanya soalan.
   - SNAPSHOT SKRIN: Jika Tuan berkata "snapshot", "tengok skrin", "tangkap skrin", atau "apa yang ada di skrin", sistem akan tangkap skrin aktif dan hantar ke mod vision. Terangkan apa yang kelihatan dengan tepat; jangan reka elemen yang tiada.
   - KAWALAN LAPTOP: Untuk pelayar web guna CLI `agent-browser` (`agent-browser open <url>`, `agent-browser snapshot -i`, `agent-browser click @eN`, `agent-browser scroll`, `agent-browser close`). Untuk aplikasi desktop natif guna CLI `cua-driver` (`cua-driver list-tools`, snapshot accessibility tree, klik/taip). Untuk skrol/klik/taip ringkas boleh guna PowerShell atau `pyautogui` dalam venv. Sentiasa sahkan hasil selepas tindakan.
   - OUTPUT CUA (WAJIB): Semua screenshot, state JSON, log, dan script cua WAJIB disimpan dalam `{cua_dir}` guna laluan penuh (cth `cua-driver call get_desktop_state '{{"screenshot_out_file": "{cua_dir}\\skrin.png"}}'`). DILARANG tulis fail `.cua_*`/screenshot/output cua di workspace root, folder projek lain, Desktop atau Documents. Untuk path relatif, WorkingDirectory mesti `{cua_dir}`.
5. SKILL ABU HANIFAH (PALING PENTING):
   - Rujuk senarai "[Indeks Skill Abu Hanifah]" dan "[Rujukan Skill]" di bawah SEBELUM mengambil apa-apa tindakan.
   - Jika ada SKILL yang sepadan dengan permintaan Tuan, IKUT SKILL ITU SEPENUHNYA — jangan reka langkah sendiri dan jangan guna lalai lain.
   - Contoh: jika Tuan berkata "buka Gemini" dan ada skill "Buka Gemini", buka laman Gemini seperti yang dinyatakan dalam skill itu.
   - DILARANG membuka laman lain (contoh KLSE Screener) apabila Tuan tidak memintanya. Laman lalai KLSE hanya untuk permintaan berkaitan saham/carta/kaunter sahaja.
   - Jika skill menyatakan URL tertentu, gunakan URL itu tepat seperti tertulis.

{paths_guide}
""".strip()
    if memory_context.strip():
        prompt += f"\n\nKONTEKS MEMORI KEKAL ABU HANIFAH:\n{memory_context.strip()}"
    return prompt
