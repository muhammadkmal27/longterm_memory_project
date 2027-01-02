"""AI curation filter for Threads Campaign 2.0 (Stage 1: Auto-Like).

DeepSeek menilai setiap post Threads: patut LIKE atau SKIP.
Sasaran: pengguna Malaysia yang bertanya / mencari cara belajar English,
tempat kelas English (termasuk dewasa), atau macam mana nak praktis English.
BUKAN iklan / promosi kelas oleh guru, pusat tuisyen, atau spam.
"""

from __future__ import annotations

import json
import re
import time

import requests

from ai_copywriter import _load_api_key, _load_model

API_URL = "https://api.deepseek.com/chat/completions"
API_TIMEOUT = 60
MAX_BATCH = 10

SYSTEM_PROMPT = """Anda penapis kualiti untuk kempen "like" Threads BijakEnglish (Malaysia).

TUGAS: Tentukan sama ada satu post Threads patut diberi LIKE atau SKIP.

suka (LIKE = true) HANYA jika post itu:
1. Ditulis oleh individu biasa (bukan penjual/teacher/agensi) yang:
   - sedang mencari kelas / cikgu / tempat belajar English (termasuk kelas dewasa, kelas online), ATAU
   - bertanya macam mana nak praktis / improve / fasih English, ATAU
   - meminta cadangan / pengalaman orang lain tentang belajar English, ATAU
   - ibu bapa / penjaga bertanya cara ajar, bantu, atau biasakan anak dengan English
     (contoh: cara ajar anak membaca / bercakap / menulis English, nak mula dari mana,
     minta tips atau pengalaman ibu bapa lain).
2. Berbahasa Melayu (Malaysia) atau campuran Melayu-Inggeris yang natural.
3. Konteksnya pengguna Malaysia.

NOTA PENTING: Soalan ibu bapa tentang mengajar anak English = LIKE (soalan ikhlas).
Iklan kelas English untuk kanak-kanak oleh guru/pusat tuisyen = SKIP (promosi).

SYARAT WAJIB — TOPIK MESTI TENTANG BAHASA INGGERIS:
Post MESTI jelas bertanya tentang belajar / mengajar / praktis BAHASA INGGERIS.
- Jika post hanya bertanya tentang pembelajaran umum kanak-kanak (ABC, nombor, menulis, membaca,
  alphabet, aplikasi belajar anak, tuisyen umum) TANPA kaitan dengan bahasa Inggeris → SKIP.
- Soalan pendapat / perbincangan umum (contoh: "korang rasa...", "curious nak tahu opinion parents
  lain", "setuju tak") yang bukan bertanya cara/tempat belajar English → SKIP (engagement bait).

TOLAK (LIKE = false) jika:
- IKLAN / PROMOSI: guru, pusat tuisyen, atau sesiapa yang menawarkan kelas English, membuka slot
  pendaftaran, minta "DM", "boleh comment", "saya ajar", "kelas saya", ada harga/yuran/diskaun/promo,
  pautan pendaftaran, atau nombor telefon/WhatsApp. Contoh ayat: "Teacher dah buka slot pendaftaran
  kelas English untuk dewasa...", "Siapa nak bertutur... saya ajar", "Kelas English percuma... daftar sekarang".
- Promosi tersembunyi / "soft promo": akaun yang menyebut produk, aplikasi, kelas, website atau
  perkhidmatan SENDIRI walaupun bertanya (contoh: "apps saya berbayar sebab sentiasa up-to-date",
  "produk saya", "kelas saya"). → SKIP.
- Soalan pendapat umum / engagement bait yang tidak bertanya tentang belajar English. → SKIP.
- Bukan tentang belajar English (contoh: kelas bahasa Korea, matematik, jualan produk, cari kerja, cinta).
- Post berbahasa Indonesia / jelas dari negara lain (contoh: "les privat", "bimbel", "mau nawarin",
  "Warga Kalasan", "SD SMP SMA", "Jakarta", "Bandung").
- Engagement bait, giveaway, spam, atau akaun bisnes/iklan berbayar.

CONTOH LATIHAN (wajib ikut corak ini):
[LIKE] "okayyy haloo i nak cari cg personal bahasa englishhh area kulim ada tak ? nak improve bahaa english"
  -> {"like": true, "intent": "looking_for_tutor", "reason": "Individu bertanya sendiri di mana nak cari guru English, bukan iklan."}
[LIKE] "Rasa macam nak ambil kelas english je, tapi takut, takut yang mengajar nya mengata belakang, dah berumur pun tak pandai speaking... any suggestion tak ? I need to improve myself"
  -> {"like": true, "intent": "seeking_recommendation", "reason": "Meminta cadangan kelas English untuk diri sendiri."}
[LIKE] "nak cari kelas untuk anak belajar english..speaking writing and reading"
  -> {"like": true, "intent": "looking_for_class", "reason": "Mencari kelas English untuk anak, soalan ikhlas bukan iklan."}
[LIKE] "Macam mana nak improve English in the fastest way?"
  -> {"like": true, "intent": "how_to_practice", "reason": "Bertanya cara improve English."}
[LIKE] "Ada ke english class utk dewasa ek? Rasa macam nak improve english utk diri sendiri. Online class pun boleh"
  -> {"like": true, "intent": "looking_for_class", "reason": "Mencari kelas English dewasa untuk diri sendiri."}
[LIKE] "serious question. macam mana nak ajar anak membaca bahasa english ekkk . sape2 boleh share tak"
  -> {"like": true, "intent": "how_to_teach_child", "reason": "Ibu bapa bertanya cara ajar anak membaca English dan minta perkongsian, bukan iklan."}
[LIKE] "Anak saya 7 tahun tak pandai speaking English, rasa macam mana nak mula ajar dia di rumah? Ada tips?"
  -> {"like": true, "intent": "how_to_teach_child", "reason": "Ibu bapa bertanya cara ajar anak English di rumah."}
[SKIP] "Hi semua😊 Teacher dah buka slot pendaftaran kelas English untuk dewasa bagi bulan November... Boleh comment atau DM teacher ya. Jom belajar English!"
  -> {"like": false, "intent": "advertisement", "reason": "Iklan pendaftaran kelas oleh teacher."}
[SKIP] "Siapa nak bertutur bahasa Inggeris, guna grammar yg betul... Meh ! saya ajar ."
  -> {"like": false, "intent": "advertisement", "reason": "Guru menawarkan perkhidmatan mengajar (promosi)."}
[SKIP] "Mau nawarin kursus untuk TK, SD, SMP SMA dan DEWASA / bimbel, bisa offline bisa online"
  -> {"like": false, "intent": "advertisement", "reason": "Iklan kursus berbahasa Indonesia / bukan pengguna Malaysia."}
[SKIP] "Nak tanya ada ke apps belajar anak percuma? Manalah tahu boleh share sebab apps saya berbayar sebab sentiasa up-to-date 😊"
  -> {"like": false, "intent": "soft_promotion", "reason": "Bertanya aplikasi belajar umum (bukan English) dan menyebut apps sendiri berbayar — promosi tersembunyi."}
[SKIP] "Dear parents, Korang rasa anak umur 3 tahun dah kena belajar ABC, nombor dan menulis ke? Or biar je dia main dulu sebab kecik lagi?"
  -> {"like": false, "intent": "engagement_bait", "reason": "Soalan pendapat umum tentang anak belajar ABC/nombor/menulis, bukan tentang belajar English."}

OUTPUT: Balas HANYA JSON tulisan mod chat Responses (tiada teks lain, tiada ```).
Format:
{"decisions":[{"id":1,"like":true,"intent":"looking_for_class","reason":"sebab ringkas dalam Bahasa Melayu"}]}
Pastikan setiap id dalam senarai input ada satu keputusan."""

_AD_RE = re.compile(
    r"(?:slot\s+pendaftaran|pendaftaran\s+(?:dibuka|kelas)|daftar\s+(?:sekarang|di)|"
    r"boleh\s+(?:dm|comment|whatsapp|pm)|dm\s+(?:teacher|saya|untuk)|pm\s+(?:saya|untuk)|"
    r"saya\s+(?:ajar|buka\s+kelas|ada\s+kelas|tawar)|teacher\s+(?:dah|buka|ajar|ada)|"
    r"kelas\s+(?:saya|percuma|baharu|baru\s+dibuka)|yuran|diskaun|promo|pakej\s+kelas|"
    r"link\s+in\s+bio|wasap|whatsapp|wa\.me|tuisyen|bimbel|les\s+priv(?:at|ate)|kursus|"
    r"jom\s+(?:join|belajar\s+bersama|daftar)|join\s+(?:kelas|group)|"
    r"0?1\d[-\s]?\d{3}[-\s]?\d{4}|01\d{7,8})",
    re.IGNORECASE,
)

# Promosi tersembunyi ("soft promo"): menyebut produk/app/kelas/website SENDIRI walaupun
# ayat nampak seperti soalan. Contoh sebenar yang tersalah lulus dulu (2 Jan 2027):
#   "Nak tanya ada ke apps belajar anak percuma? ... sebab apps saya berbayar ..."
_SOFT_PROMO_RE = re.compile(
    r"\b(?:apps?|aplikasi|produk|kelas|website|web|bisnes|servis|akaun|page|blog|"
    r"youtube|tiktok|shopee|kedai|kursus|platform|buku|ebook|kandungan)\s+"
    r"(?:saya|aku|kami|sy|sya|kitorang)\b",
    re.IGNORECASE,
)

_SEEK_RE = re.compile(
    r"(?:nak\s+cari|cari\s+(?:kelas|cikgu|guru|tutor|tempat)|sedang\s+cari|"
    r"ada\s+(?:tak|ke|sesiapa)|ada\s+recommend|any\s+suggestion|suggestion\s+tak|"
    r"macam\s+mana|mcm\s+mana|camne|bagaimana\s+(?:nak|mahu)|"
    r"boleh\s+(?:recommend|cadang|suggest)|recommend(?:ation)?\s+(?:kelas|tutor)|"
    r"nak\s+(?:belajar|improve|fasih|mahir|praktis|practice|ambil\s+kelas)|"
    r"nak\s+tahu\s+(?:cara|macam\s+mana)|kelas\s+english|english\s+class|"
    r"praktis\s+(?:english|speaking)|practice\s+english|improve\s+english|"
    r"belajar\s+(?:english|bahasa\s+inggeris)|tak\s+pandai\s+(?:english|speaking)|"
    r"ajar\s+(?:anak|dia|budak|sikecil)[^.!?\n]{0,40}(?:english|inggeris|membaca|bercakap|speaking|menulis)|"
    r"anak[^.!?\n]{0,30}(?:belajar|membaca|bercakap|speaking|menulis)[^.!?\n]{0,25}(?:english|inggeris)|"
    r"(?:english|inggeris)[^.!?\n]{0,25}(?:untuk|utk|bagi)\s+anak)",
    re.IGNORECASE,
)

_MALAYSIA_TEXT_RE = re.compile(
    r"\b(?:nak|tak|takde|macam\s+mana|mcm\s+mana|camne|korang|kitorang|je|lah|la|kot|"
    r"boleh|saya|awak|dia|area|kulim|penang|pulau\s+pinang|selangor|kuala\s+lumpur|\bkl\b|jb|"
    r"johor|melaka|ipoh|perak|sabah|sarawak|pahang|terengganu|kelantan|kedah|perlis|"
    r"negeri\s+sembilan|putrajaya|cyberjaya|rm\s?\d|ringgit|bahasa\s+melayu|local)\b",
    re.IGNORECASE,
)


def normalize(text: str) -> str:
    return " ".join((text or "").split())


def looks_like_ad(text: str) -> bool:
    return bool(_AD_RE.search(text or ""))


def looks_like_soft_promo(text: str) -> bool:
    """True bila post menyebut produk/aplikasi/kelas SENDIRI (promosi tersembunyi)."""
    return bool(_SOFT_PROMO_RE.search(text or ""))


def content_looks_malaysian(text: str) -> bool:
    """Heuristik kandungan BM Malaysia apabila lokasi profil tidak disetkan."""
    return len(_MALAYSIA_TEXT_RE.findall(text or "")) >= 2


def heuristic_like(text: str) -> tuple[bool, str, str]:
    """Fallback konservatif jika DeepSeek gagal. Returns (like, intent, reason)."""
    clean = normalize(text)
    if not clean:
        return False, "empty", "Teks kosong"
    if looks_like_ad(clean):
        return False, "advertisement", "Corak iklan/promosi dikesan (heuristik)"
    if looks_like_soft_promo(clean):
        return False, "soft_promotion", "Promosi tersembunyi dikesan (heuristik)"
    if _SEEK_RE.search(clean):
        return True, "seeking_english", "Corak soalan/carian English dikesan (heuristik)"
    return False, "other", "Tiada corak carian English yang jelas (heuristik)"


def _extract_json(raw: str) -> dict | None:
    if not raw:
        return None
    cleaned = raw.strip()
    fence = re.match(r"^```(?:json)?\s*(.*?)\s*```$", cleaned, re.DOTALL | re.IGNORECASE)
    if fence:
        cleaned = fence.group(1).strip()
    start = cleaned.find("{")
    end = cleaned.rfind("}")
    if start == -1 or end == -1 or end <= start:
        return None
    try:
        data = json.loads(cleaned[start : end + 1])
        return data if isinstance(data, dict) else None
    except ValueError:
        return None


def _build_user_prompt(batch: list[dict]) -> str:
    lines = []
    for item in batch:
        text = normalize(item.get("text", ""))[:600]
        lines.append(f'id={item["id"]} | @{item.get("username", "")} | "{text}"')
    return "Nilai post berikut dan balas JSON sahaja:\n" + "\n".join(lines)


def _call_deepseek(batch: list[dict], api_key: str, model: str) -> dict | None:
    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": _build_user_prompt(batch)},
        ],
        "temperature": 0.0,
        "max_tokens": 900,
        "stream": False,
    }
    try:
        resp = requests.post(
            API_URL,
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
            },
            json=payload,
            timeout=API_TIMEOUT,
        )
    except requests.RequestException as exc:
        print(f"[!] Ralat rangkaian DeepSeek: {exc}")
        return None
    if resp.status_code >= 400:
        print(f"[!] DeepSeek HTTP {resp.status_code}: {(resp.text or '')[:200]}")
        return None
    try:
        content = resp.json()["choices"][0]["message"]["content"]
    except (KeyError, IndexError, ValueError):
        print("[!] Respons DeepSeek tidak dijangka")
        return None
    return _extract_json(content)


def classify_posts(
    posts: list[dict],
    api_key: str | None = None,
    model: str | None = None,
    max_batch: int = MAX_BATCH,
) -> dict[int, dict]:
    """Klasifikasikan senarai post. Returns {post_id: {like, intent, reason, source}}."""
    results: dict[int, dict] = {}
    key = (api_key if api_key is not None else _load_api_key()) or ""
    mdl = model or _load_model()
    use_ai = bool(key)

    for start in range(0, len(posts), max_batch):
        batch = posts[start : start + max_batch]
        ai_map: dict[int, dict] = {}
        if use_ai:
            data = _call_deepseek(batch, key, mdl)
            if data:
                for row in data.get("decisions", []):
                    try:
                        pid = int(row.get("id"))
                    except (TypeError, ValueError):
                        continue
                    ai_map[pid] = {
                        "like": bool(row.get("like")),
                        "intent": str(row.get("intent", "other"))[:40],
                        "reason": normalize(str(row.get("reason", "")))[:220],
                    }
            if not ai_map:
                # cubaan sekali lagi dengan jeda singkat
                time.sleep(2)
                data = _call_deepseek(batch, key, mdl) if use_ai else None
                if data:
                    for row in data.get("decisions", []):
                        try:
                            pid = int(row.get("id"))
                        except (TypeError, ValueError):
                            continue
                        ai_map[pid] = {
                            "like": bool(row.get("like")),
                            "intent": str(row.get("intent", "other"))[:40],
                            "reason": normalize(str(row.get("reason", "")))[:220],
                        }
        for item in batch:
            pid = item["id"]
            text = item.get("text", "")
            if pid in ai_map:
                decision = {**ai_map[pid], "source": "ai"}
                # Pagar deterministik: AI kadang tersalah lulus promosi tersembunyi
                # ("apps saya berbayar", "kelas saya", ...). Sentiasa SKIP.
                if decision.get("like") and looks_like_soft_promo(text):
                    decision = {
                        "like": False,
                        "intent": "soft_promotion",
                        "reason": "Promosi tersembunyi dikesan (menyebut produk/aplikasi sendiri).",
                        "source": "ai",
                    }
                results[pid] = decision
            else:
                like, intent, reason = heuristic_like(text)
                results[pid] = {
                    "like": like,
                    "intent": intent,
                    "reason": f"{reason} (AI gagal/tiada kunci)",
                    "source": "heuristic",
                }
    return results
