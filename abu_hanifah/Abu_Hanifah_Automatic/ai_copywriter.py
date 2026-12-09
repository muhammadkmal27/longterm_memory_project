"""DeepSeek-powered ad copy generator for Threads variations 2 & 3.

Dua mod berbeza:
  * Mod "core" (Variasi 2): HOOK kekal, CORE dijana AI, penutup sistem.
  * Mod "hook" (Variasi 3): SELURUH TEKS ASAL dikekalkan 100%, hanya HOOK
    (ayat pembuka) dijana semula setiap jam supaya tidak nampak spam.

Jumlah keseluruhan mesti di bawah 500 aksara (had Threads).
"""

from __future__ import annotations

import os
import random
import re
import time
from pathlib import Path

import requests

from generator import CLOSING_CALLS
from templates_v2 import FIXED_HOOK as HOOK_V2
from templates_v3 import FIXED_BODY as BODY_V3, FIXED_HOOK as HOOK_V3

BASE_DIR = Path(__file__).resolve().parent
SIBLING_ENV = BASE_DIR.parent / "Abu_Hanifah_Open_Interpreter" / ".env"

TARGET_URL = "http://bijakenglish.imat.my/"
MAX_TOTAL_CHARS = 480   # had Threads 500, tinggalkan ruang keselamatan
API_TIMEOUT = 60

SYSTEM_PROMPT = (
    "Anda penulis iklan Threads untuk produk BijakEnglish. Tulis dalam Bahasa Melayu Malaysia santai "
    "seperti orang bercakap di Threads. JANGAN guna Bahasa Indonesia. JANGAN guna Markdown, tajuk, "
    "emoji, atau senarai bernombor. JANGAN tulis pautan (pautan disediakan oleh sistem)."
)

# Had panjang hook Variasi 3 supaya hook + badan asal kekal di bawah 480 aksara
MAX_HOOK_V3 = MAX_TOTAL_CHARS - len(BODY_V3) - 2

VARIATION_SPECS: dict[int, dict] = {
    2: {
        "mode": "core",
        "hook": HOOK_V2,
        "max_core": 250,
        "angles": [
            "tulis word versi asal: nasihat tulis word baru biar lekat, kemudian tengok terjemahan terus dari subtitle",
            "fokus klik terus subtitle: tekan perkataan pada subtitle untuk maksud segera tanpa buka kamus",
            "transkrip interaktif lengkap: pemain video dengan transkrip interaktif dan 2 subtitle serentak",
            "rutin harian mudah: disiplin tulis perkataan baru setiap hari dengan panduan video",
            "dengar sambil catat vocab: asah pendengaran ceramah sambil mencatat perbendaharaan kata",
            "bina kelancaran 2 bulan: matlamat fasih 2 bulan menerusi latihan aktif harian",
            "telinga dan minda selari: latihan dengar dan lihat serentak dengan pop-up maksud",
            "solusi tak perlu kamus: teknologi dwibahasa yang jimat masa belajar",
        ],
        "instructions": (
            "- Dua perenggan pendek dipisahkan SATU baris kosong.\n"
            "- Perenggan 1: satu tip praktikal tentang menulis perkataan baru supaya melekat.\n"
            "- Perenggan 2: mula dengan ayat seperti 'Cuba pakai website saya' atau 'Dalam website saya', "
            "sebut video ada 2 subtitle (Melayu & English), boleh klik perkataan pada subtitle untuk lihat "
            "maksud (rujuk gambar), serta harga RM50 setahun.\n"
        ),
        "theme_words": ("subtitle", "ayat demi ayat", "mufti menk"),
    },
    3: {
        "mode": "hook",
        "hook": HOOK_V3,
        "body": BODY_V3,
        "max_hook": MAX_HOOK_V3,
        "angles": [
            "soalan terus kepada pembaca tentang kemahiran English mereka",
            "soalan santai jika masih tercari-cari cara belajar English",
            "soalan tentang rasa macam mana bila bercakap English masih kekok",
            "soalan jika hafal banyak perkataan English tapi masih tak lancar bercakap",
            "soalan ringkas ajak cuba cara belajar English yang berbeza",
            "soalan tentang target nak fasih English dalam masa terdekat",
            "soalan santai tentang duit kelas tuisyen English yang mahal",
            "soalan ringkas untuk yang nak tambah vocab English",
            "soalan tentang vocabulary English yang selalu terlupa",
            "soalan jika dah bertahun belajar English tapi masih tak nampak hasil",
        ],
        "instructions": (
            "- Hasilkan SATU ayat pembuka (hook) sahaja, panjang 15 hingga 70 aksara.\n"
            "- WAJIB mengandungi perkataan 'English' (atau 'Inggeris') supaya pembaca "
            "terus faham topiknya — contoh: 'Nak fasih English?', 'Kekok cakap English?'.\n"
            "- Boleh berbentuk soalan santai atau ayat ajakan pendek.\n"
            "- Kekalkan nada mesra Threads dan guna perkataan Malaysia sahaja.\n"
            "- JANGAN tulis hook yang hanya sebut 'perkataan', 'vocab', atau 'kelas' "
            "tanpa menyebut English — pembaca tidak akan faham konteksnya.\n"
        ),
        "theme_words": ("subtitle", "ayat demi ayat", "mufti menk", "perbualan harian"),
    },
}


def _load_api_key() -> str:
    """Prefer process environment, then sibling Open Interpreter .env (never hardcoded)."""
    key = (os.getenv("DEEPSEEK_API_KEY") or "").strip()
    if key:
        return key
    if SIBLING_ENV.is_file():
        for line in SIBLING_ENV.read_text(encoding="utf-8", errors="replace").splitlines():
            line = line.strip()
            if line.startswith("DEEPSEEK_API_KEY=") and not line.startswith("#"):
                return line.split("=", 1)[1].strip().strip('"').strip("'")
    return ""


def _load_model() -> str:
    """Strip LiteLLM-style prefixes (e.g. 'deepseek/deepseek-flash') for the raw API."""
    raw = (os.getenv("DEEPSEEK_MODEL") or "deepseek-chat").strip()
    if SIBLING_ENV.is_file():
        for line in SIBLING_ENV.read_text(encoding="utf-8", errors="replace").splitlines():
            line = line.strip()
            if line.startswith("DEEPSEEK_MODEL=") and not line.startswith("#"):
                raw = line.split("=", 1)[1].strip()
                break
    name = raw.split("/")[-1] if "/" in raw else raw
    # Model alias 'flash'/'v4' bukan nama API awam; guna deepseek-chat yang sah.
    if any(tag in name.lower() for tag in ("flash", "v4", "reasoner")):
        return "deepseek-chat"
    return name or "deepseek-chat"


def _build_user_prompt(angle: str, avoid: list[str], spec: dict) -> str:
    avoid_block = ""
    if avoid:
        joined = "\n".join(f"- {t[:110]}" for t in avoid[:5])
        avoid_block = f"\nJANGAN ulang pembukaan atau ayat yang sama seperti ini:\n{joined}\n"
    if spec["mode"] == "hook":
        return (
            "Hasilkan HOOK sahaja untuk iklan Threads (badan ayat dan pautan ditambah sistem).\n"
            f"Sudut untuk jam ini: {angle}.\n"
            "Syarat:\n"
            f"{spec['instructions']}"
            f"- Panjang hook MESTI kurang daripada {spec['max_hook']} aksara.\n"
            "- Jangan tulis pautan, jangan tulis harga RM50, jangan tulis badan ayat.\n"
            f"{avoid_block}"
            "Balas dengan hook sahaja."
        )
    return (
        "Hasilkan BAHAGIAN CORE sahaja untuk iklan Threads (hook dan pautan ditambah sistem).\n"
        f"Sudut untuk jam ini: {angle}.\n"
        "Syarat:\n"
        f"{spec['instructions']}"
        f"- Jumlah keseluruhan core MESTI kurang daripada {spec['max_core'] - 10} aksara.\n"
        "- Jangan tulis hook, jangan tulis pautan, jangan tulis tanda harga lain.\n"
        f"{avoid_block}"
        "Balas dengan core sahaja."
    )


def _clean_paragraphs(text: str) -> str:
    """Kemaskan jarak dalam setiap perenggan tanpa mengubah perkataan."""
    paragraphs = [
        " ".join(p.split())
        for p in re.split(r"\n\s*\n", (text or "").replace("\r", ""))
        if p.strip()
    ]
    return "\n\n".join(paragraphs)


def _assemble_core(core: str, hook: str) -> str:
    """Mod core: hook kekal + core AI + penutup sistem."""
    body = _clean_paragraphs(core)
    closing = random.choice(CLOSING_CALLS)
    return f"{hook}\n\n{body}\n\n{closing}"


def _assemble_hook(hook: str, body: str) -> str:
    """Mod hook: hook AI + badan asal 100% + penutup asal."""
    clean_hook = " ".join((hook or "").split()).strip().strip('"').strip("'")
    return f"{clean_hook}\n\n{body}"


def _normalize(text: str) -> str:
    return " ".join((text or "").split())


def validate(text: str, variation: int = 2) -> tuple[bool, str]:
    """Reject unsafe or off-format copy before it ever reaches Threads."""
    spec = VARIATION_SPECS.get(variation)
    if not spec:
        return False, f"variasi {variation} tiada spesifikasi AI"

    clean = (text or "").replace("\r", "").strip()
    flat = _normalize(clean)
    if not flat:
        return False, "teks kosong"

    if spec["mode"] == "core":
        if not clean.startswith(spec["hook"]):
            return False, f"hook kekal Variasi {variation} tiada / berubah"
    else:
        body_norm = _normalize(spec["body"])
        if body_norm not in flat:
            return False, "badan ayat asal tidak lengkap / telah diubah"
        hook_part = flat.split(body_norm, 1)[0].strip()
        if len(hook_part) < 12:
            return False, f"hook terlalu pendek ({len(hook_part)} aksara)"
        if len(hook_part) > spec["max_hook"]:
            return False, f"hook terlalu panjang ({len(hook_part)}/{spec['max_hook']})"
        if re.search(r"[#*`>]|\*\*|https?://", hook_part):
            return False, "hook mengandungi Markdown atau pautan"
        # Pembaca mesti tahu topiknya dari hook sahaja.
        if not re.search(r"\b(?:english|inggeris)\b", hook_part, re.IGNORECASE):
            return False, "hook tiada perkataan 'English' — konteks tidak jelas"

    if len(clean) > MAX_TOTAL_CHARS:
        return False, f"melebihi had aksara ({len(clean)}/{MAX_TOTAL_CHARS})"
    if len(flat) < 260:
        return False, f"terlalu pendek ({len(flat)} aksara)"
    if "bijakenglish.imat.my" not in flat.lower():
        return False, "tiada pautan bijakenglish"
    if not re.search(r"\bRM\s?50\b", flat, re.IGNORECASE):
        return False, "tiada harga RM50"
    if re.search(r"[#*`>]|\*\*", clean):
        return False, "mengandungi Markdown"

    lower = flat.lower()
    if not any(w in lower for w in spec["theme_words"]):
        return False, "tema variasi tidak hadir"

    banned = ("bisa", "enggak", "nggak", "gimana", "banget", "udah", "kapan")
    found = [w for w in banned if re.search(rf"\b{w}\b", flat, re.IGNORECASE)]
    if found:
        return False, f"kosa kata Indonesia: {', '.join(found)}"
    return True, clean


def generate(recent_texts: list[str] | None = None, max_tries: int = 3, variation: int = 2) -> tuple[bool, str, str]:
    """Generate one fresh post for the given variation. Returns (ok, text_or_message, reason_or_angle)."""
    spec = VARIATION_SPECS.get(variation)
    if not spec:
        return False, f"Variasi {variation} tidak menggunakan laluan AI", "NO_SPEC"

    api_key = _load_api_key()
    if not api_key:
        return False, "DEEPSEEK_API_KEY tidak dijumpai dalam persekitaran atau .env", "NO_KEY"

    avoid = [t for t in (recent_texts or []) if t]
    last_error = "tiada cubaan"
    for attempt in range(1, max_tries + 1):
        angle = random.choice(spec["angles"])
        payload = {
            "model": _load_model(),
            "messages": [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": _build_user_prompt(angle, avoid, spec)},
            ],
            "temperature": 1.05,
            "max_tokens": 160 if spec["mode"] == "hook" else 330,
            "stream": False,
        }
        try:
            resp = requests.post(
                "https://api.deepseek.com/chat/completions",
                headers={
                    "Authorization": f"Bearer {api_key}",
                    "Content-Type": "application/json",
                },
                json=payload,
                timeout=API_TIMEOUT,
            )
        except requests.RequestException as exc:
            last_error = f"ralat rangkaian: {exc}"
            time.sleep(2 * attempt)
            continue

        if resp.status_code == 401:
            return False, "Kunci DeepSeek tidak sah (401)", "AUTH"
        if resp.status_code == 429:
            last_error = "kadar had DeepSeek (429)"
            time.sleep(5 * attempt)
            continue
        if resp.status_code >= 400:
            last_error = f"DeepSeek HTTP {resp.status_code}"
            time.sleep(2 * attempt)
            continue

        try:
            raw = resp.json()["choices"][0]["message"]["content"]
        except (KeyError, IndexError, ValueError):
            last_error = "respons DeepSeek tidak dijangka"
            continue

        if spec["mode"] == "hook":
            one_line = " ".join((raw or "").split()).strip().strip('"').strip("'")
            if not one_line:
                last_error = "hook kosong"
                continue
            if _normalize(one_line) in [_normalize(a) for a in avoid]:
                last_error = "hook berulang"
                continue
            full_text = _assemble_hook(one_line, spec["body"])
        else:
            if len(_normalize(raw)) > spec["max_core"]:
                last_error = "core terlalu panjang"
                continue
            full_text = _assemble_core(raw, spec["hook"])

        ok, result = validate(full_text, variation=variation)
        if ok:
            return True, result, angle
        last_error = result
        avoid.append(full_text[:140])

    return False, last_error, "VALIDATION_FAILED"
