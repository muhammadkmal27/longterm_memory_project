"""Self-learning skill library manager for Abu Hanifah (Hermes SKILL.md auto-capture)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
import re

from persistent_memory import sanitize_memory_text

MYT = timezone(timedelta(hours=8))
_SLUG_RE = re.compile(r"[^a-z0-9]+")
_CORE_SKILLS = frozenset({
    "autonomi-penuh.md",
    "detect-mockups.md",
    "manage-project.md",
    "post-mortem.md",
    "price-quotation-formats.md",
    "safeguard-pentest.md",
})
_TRIVIAL_PROMPT_RE = re.compile(
    r"^(?:hai|hello|terima\s+kasih|tq|ok|semak\s+(?:status|memori|cpu|ram|antigravity)|"
    r"status\s+|senarai\s+skill|baki\s+(?:kredit|token|kuota)|echo\b)",
    re.IGNORECASE,
)
_ERROR_REPLY_RE = re.compile(
    r"\b(?:maaf|ralat|gagal|tidak\s+dijumpai|dibatalkan|disekat|terhenti|anda\s+pasti|tak\s+dapat|tidak\s+memulangkan)\b",
    re.IGNORECASE,
)
_BRAIN_LESSON_RE = re.compile(
    r"\b(?:lokasi|alamat|pintasan|appdata|laluan|cara\s+|lepas\s+ni|lain\s+kali|jika\s+buka|bila\s+buka|"
    r"betulkan|baiki|cipta|bina|pasang|tukar\s+tetapan|kemas\s+kini)\b",
    re.IGNORECASE,
)
_BRAIN_CONFIRM_RE = re.compile(r"\b(?:berjaya|dibuka|dicipta|disimpan|dipasang|ditukar|selesai|lokasi|aktif)\b", re.IGNORECASE)

# Perintah shell yang mencipta/menulis fail — ini BUKAN skill. Simpan hanya
# niat sebenar ("buka FCC"), bukan arahan PowerShell yang menjana fail itu.
_SHELL_COMMAND_RE = re.compile(
    r"(?:Out-File|Set-Content|Add-Content|New-Item|New-Object|Write-Output|"
    r"\$\w+\s*=|Start-Process|Invoke-Expression|iex\s|echo\s+['\"]|>>|"
    r"usermod|choco\s+install|npm\s+i(?:nstall)?\s|pip\s+install)",
    re.IGNORECASE,
)

_SKILL_URL_RE = re.compile(r"https?://[^\s\"'<>)\]`*]+")
_QUERY_STOPWORDS = frozenset({
    "buka", "bukalah", "open", "buka kan", "tolong", "sila", "saya", "aku", "nak", "mahu",
    "pergi", "singgah", "lancarkan", "launch", "start", "process", "powershell",
    "website", "laman", "web", "page", "tab", "baru", "baharu", "ini", "itu", "yang",
    "untuk", "dan", "atau", "di", "ke", "dalam", "pada", "ya", "ok", "abuhanifah",
    "abu", "hanifah",
    # Kata pengisi percakapan — bukan sebahagian nama aplikasi.
    "boleh", "bolehkah", "tak", "tidak", "ke", "kah", "cuba", "sekali", "lagi",
    "balik", "semula", "dapat", "mau", "please", "again", "kembali", "proses",
    "matikan", "hidupkan", "jalankan", "app", "aplikasi", "program", "software",
})


def _skill_tokens(text: str) -> list[str]:
    """Lowercase word tokens without generic command words."""
    words = re.findall(r"[a-z0-9]+", (text or "").lower())
    return [w for w in words if w not in _QUERY_STOPWORDS and len(w) >= 2]


def find_skill_url(query: str, skills_dir: Path) -> tuple[str, str] | None:
    """Return (url, skill_title) when a saved skill precisely covers this request.

    A user-recorded skill always wins over hardcoded shortcuts. Example:
    "buka api deepseek" must use the skill that points to platform.deepseek.com/usage
    instead of the generic "deepseek" shortcut.
    """
    root = Path(skills_dir)
    if not root.is_dir():
        return None
    query_tokens = _skill_tokens(query)
    if not query_tokens:
        return None
    wanted = set(query_tokens)

    best: tuple[tuple[int, int, int], str, str] | None = None
    for path in sorted(root.glob("*.md")):
        if not path.is_file():
            continue
        try:
            body = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        urls = _SKILL_URL_RE.findall(body)
        if not urls:
            continue

        title = next(
            (ln[2:].strip() for ln in body.splitlines() if ln.startswith("# ")),
            path.stem,
        )
        haystack = f"{path.stem} {title} {body}".lower()
        skill_tokens = set(_skill_tokens(haystack))

        # Hanya skill yang meliputi SEMUA kata kunci permintaan layak dipertimbang.
        if not wanted.issubset(skill_tokens):
            continue

        title_tokens = set(_skill_tokens(f"{path.stem} {title}"))
        extras = len(title_tokens - wanted)          # kata tambahan dalam tajuk skill
        matched = len(wanted & title_tokens)         # kata permintaan ada dalam tajuk
        rank = (-matched, extras, len(title))
        if best is None or rank < best[0]:
            best = (rank, urls[0].rstrip(".,;)"), title)

    return (best[1], best[2]) if best else None


def list_skills(skills_dir: Path) -> list[str]:
    """List saved Markdown skill names safely."""
    root = Path(skills_dir)
    if not root.is_dir():
        return []
    return sorted(p.stem for p in root.glob("*.md") if p.is_file())


_WEB_HINT_RE = re.compile(r"\b(?:web|browser|pelayar|laman|website|online|chrome)\b", re.IGNORECASE)
# Laluan Windows boleh mengandungi ruang (cth "C:\Program Files\...").
_EXE_PATH_RE = re.compile(r"([A-Za-z]:\\[^\n\r\"'<>|`]+?\.exe)", re.IGNORECASE)
_APPSFOLDER_RE = re.compile(r"(shell:AppsFolder\\[^\s\"'`<>|]+!App)", re.IGNORECASE)
_APP_NOISE = frozenset({"aplikasi", "app", "program", "software"})


def find_skill_desktop_app(query: str, skills_dir: Path) -> tuple[str, str] | None:
    """Return (launch_target, skill_title) for a saved desktop-app skill.

    Examples:
      "buka whatsapp"          -> skill "Buka WhatsApp Desktop" -> path to .exe
      "buka aplikasi whatsapp" -> same
      "buka whatsapp web"      -> None (web is a browser request, not desktop)
    """
    root = Path(skills_dir)
    if not root.is_dir():
        return None
    if _WEB_HINT_RE.search(query or ""):
        return None

    tokens = {t for t in _skill_tokens(query) if t not in _APP_NOISE}
    if not tokens:
        return None

    best: tuple[tuple[int, int], str, str] | None = None
    for path in sorted(root.glob("*.md")):
        if not path.is_file():
            continue
        try:
            body = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue

        # AppsFolder id (MSIX/Store) diutamakan: melancarkan .exe terus dari
        # WindowsApps sering gagal ("Access is denied") atau tersangkut tanpa tetingkap.
        targets = _APPSFOLDER_RE.findall(body) or _EXE_PATH_RE.findall(body)
        if not targets:
            continue

        title = next(
            (ln[2:].strip() for ln in body.splitlines() if ln.startswith("# ")),
            path.stem,
        )
        title_tokens = set(_skill_tokens(f"{path.stem} {title}"))
        if not tokens.issubset(title_tokens):
            continue

        extras = len(title_tokens - tokens)
        rank = (-len(tokens & title_tokens), extras)
        if best is None or rank < best[0]:
            best = (rank, targets[0].strip(), title)

    return (best[1], best[2]) if best else None


def load_relevant_skills(query: str, skills_dir: Path, max_chars: int = 1600) -> str:
    """Return FULL contents of matching skills so the AI always follows them.

    Matching ignores conversational filler ("boleh tak", "sekali lagi", "tolong")
    and weighs title matches higher than body matches.
    """
    root = Path(skills_dir)
    if not root.is_dir():
        return ""
    tokens = set(_skill_tokens(query))
    if not tokens:
        return ""

    matched: list[tuple[int, str, str]] = []
    for path in sorted(root.glob("*.md")):
        try:
            body = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        title = next((ln[2:].strip() for ln in body.splitlines() if ln.startswith("# ")), path.stem)
        title_tokens = set(_skill_tokens(f"{path.stem} {title}"))
        body_lower = body.lower()

        title_hits = len(tokens & title_tokens)
        body_hits = sum(1 for t in tokens if t in body_lower)
        if not (title_hits or body_hits):
            continue
        score = title_hits * 3 + body_hits
        matched.append((score, path.name, sanitize_memory_text(body.strip())))

    matched.sort(key=lambda item: (-item[0], item[1]))
    parts: list[str] = []
    total = 0
    for _, name, body in matched[:4]:
        block = f"### Skill: {name}\n{body}"
        if total + len(block) > max_chars:
            remaining = max_chars - total
            if remaining > 200:
                parts.append(block[:remaining].rstrip())
            break
        parts.append(block)
        total += len(block)
    return "\n\n".join(parts)


@dataclass(frozen=True)
class SkillMatch:
    """Padanan skill yang cukup yakin untuk disuntik sebagai arahan wajib."""

    name: str
    title: str
    content: str
    coverage: float
    title_hits: int


_INTENT_TOKEN_NOISE = frozenset({"skill", "dipelajari", "belajar", "ilmu", "rujukan"})
_GENERIC_TITLE_TOKENS = frozenset({
    "baca", "komen", "ulasan", "review", "balas", "reply", "post", "hantar", "tulis",
    "skrip", "kod", "fail", "file", "web", "website", "laman", "online", "baru",
})
_META_SKILL_FILES = frozenset({
    "learned-sentiasa-rujuk-skill.md",
    "learned-pengurusan-skill.md",
    "learned-singkatan-t-teruskan.md",
})


def find_confident_skill(query: str, skills_dir: Path) -> SkillMatch | None:
    """Cari SATU skill yang padan dengan yakin berdasarkan tajuknya.

    Berbeza daripada ``load_relevant_skills`` (padanan longgar untuk carian),
    fungsi ini memerlukan sekurang-kurangnya 60% kata kunci permintaan muncul
    dalam tajuk skill. Pengecualian 50% hanya untuk permintaan dua kata atau
    kurang dengan satu kata kunci khusus (bukan kata generik seperti "baca"
    atau "komen"). Fail peraturan meta juga dikecualikan. Jika tiada padanan
    yakin, pulangkan None supaya skrip lama tidak dipaksa ke atas tugasan baharu.
    """
    root = Path(skills_dir)
    if not root.is_dir():
        return None
    tokens = set(_skill_tokens(query)) - _INTENT_TOKEN_NOISE
    if not tokens:
        return None

    best: tuple[tuple[float, int, int, str], SkillMatch] | None = None
    for path in sorted(root.glob("*.md")):
        if not path.is_file() or path.name.lower() in _META_SKILL_FILES:
            continue
        try:
            body = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        title = next(
            (ln[2:].strip() for ln in body.splitlines() if ln.startswith("# ")),
            path.stem,
        )
        title_tokens = set(_skill_tokens(f"{path.stem} {title}")) - _INTENT_TOKEN_NOISE
        hits = tokens & title_tokens
        if not hits:
            continue
        # Kata generik seperti "baca" atau "komen" sahaja tidak cukup untuk
        # mengikat tugasan baharu kepada skrip lama.
        if not (hits - _GENERIC_TITLE_TOKENS):
            continue
        coverage = len(hits) / len(tokens)
        confident = coverage >= 0.6 or (
            coverage >= 0.5
            and len(tokens) <= 2
            and len(hits) == 1
        )
        if not confident:
            continue
        score = (coverage, len(hits), -len(title_tokens - tokens), path.name)
        match = SkillMatch(
            name=path.name,
            title=sanitize_memory_text(title),
            content=sanitize_memory_text(body.strip()),
            coverage=coverage,
            title_hits=len(hits),
        )
        if best is None or score > best[0]:
            best = (score, match)
    return best[1] if best else None


def load_confident_skills(query: str, skills_dir: Path, max_chars: int = 2400) -> str:
    """Pulangkan kandungan SATU skill yang padan yakin, atau string kosong."""
    match = find_confident_skill(query, skills_dir)
    if match is None:
        return ""
    block = f"### Skill: {match.name}\n{match.content}"
    return block[:max_chars].rstrip()


def build_skill_index(skills_dir: Path, max_chars: int = 3200) -> str:
    """Return a compact index of EVERY skill so the AI never forgets what it has."""
    root = Path(skills_dir)
    if not root.is_dir():
        return ""
    files = sorted(p for p in root.glob("*.md") if p.is_file())
    if not files:
        return ""

    rows: list[str] = []
    total = 0
    for path in files:
        title = path.stem
        try:
            for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
                stripped = line.strip()
                if stripped.startswith("# "):
                    title = stripped[2:].strip()
                    break
        except OSError:
            pass
        entry = f"- {sanitize_memory_text(title)[:90]} (`{path.name}`)"
        if total + len(entry) > max_chars:
            remaining = len(files) - len(rows)
            rows.append(f"- (dan {remaining} skill lain — sebut 'senarai skill' untuk lihat semua)")
            break
        rows.append(entry)
        total += len(entry)
    return "\n".join(rows)


def build_skill_catalogue(skills_dir: Path, max_chars: int = 1200) -> str:
    """Senarai tajuk pendek untuk konteks memori; bukan arahan wajib.

    Hanya nama tugas disenaraikan (tanpa laluan fail atau kandungan penuh)
    supaya model tahu skill yang wujud tanpa terdorong menggunakannya untuk
    tugasan yang tidak berkaitan.
    """
    root = Path(skills_dir)
    if not root.is_dir():
        return ""
    titles: list[str] = []
    seen: set[str] = set()
    total = 0
    for path in sorted(p for p in root.glob("*.md") if p.is_file()):
        if path.name.lower() in _META_SKILL_FILES:
            continue
        title = path.stem
        try:
            for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
                if line.startswith("# "):
                    title = line[2:].strip()
                    break
        except OSError:
            pass
        clean = sanitize_memory_text(title).replace("Skill Dipelajari:", "").strip()
        clean = re.sub(r"^Skill:\s*", "", clean, flags=re.IGNORECASE).strip()
        if not clean or clean.lower() in seen:
            continue
        seen.add(clean.lower())
        entry = f"- {clean[:100]}"
        if total + len(entry) > max_chars:
            break
        titles.append(entry)
        total += len(entry) + 1
    return "\n".join(titles)


def load_learned_skill_summary(skills_dir: Path, max_items: int = 8, max_chars: int = 900) -> str:
    """Return concise one-line summaries of custom/learned skills for startup & Live memory."""
    root = Path(skills_dir)
    if not root.is_dir():
        return ""
    files = [p for p in root.glob("*.md") if p.is_file() and p.name.lower() not in _CORE_SKILLS]
    files.sort(key=lambda p: p.stat().st_mtime, reverse=True)
    lines: list[str] = []
    total = 0
    for path in files[:max_items]:
        try:
            raw_lines = [ln.strip().lstrip("#*- ").strip() for ln in path.read_text(encoding="utf-8", errors="replace").splitlines() if ln.strip()]
        except OSError:
            continue
        snippet = sanitize_memory_text(" — ".join(raw_lines[:3]))[:180]
        if not snippet:
            continue
        entry = f"- ({path.name}) {snippet}"
        if total + len(entry) > max_chars:
            break
        lines.append(entry)
        total += len(entry)
    return "\n".join(lines)


def should_auto_learn(prompt: str, reply: str, source: str = "agy") -> bool:
    """Return True when a completed task contains reusable procedural or location knowledge."""
    clean_p = " ".join((prompt or "").split())
    clean_r = " ".join((reply or "").split())
    if len(clean_p) < 12 or len(clean_r) < 35:
        return False
    if _TRIVIAL_PROMPT_RE.search(clean_p) or _ERROR_REPLY_RE.search(clean_r):
        return False
    if _SHELL_COMMAND_RE.search(clean_p):
        # Ini perintah menulis fail, bukan prosedur yang boleh diguna semula.
        return False
    if source == "agy":
        return True
    return bool(_BRAIN_LESSON_RE.search(clean_p) and _BRAIN_CONFIRM_RE.search(clean_r))


def _derive_title(prompt: str) -> str:
    words = [w for w in re.findall(r"[A-Za-z0-9_-]+", prompt or "") if w.lower() not in {"tolong", "saya", "anda", "cuba", "untuk", "yang", "dekat", "dalam"}]
    return " ".join(words[:6]) or (prompt or "")[:50]


def save_learned_skill(skills_dir: Path, title: str, instructions: str) -> tuple[bool, str]:
    """Persist a learned workflow runbook as learned-<slug>.md without path traversal."""
    root = Path(skills_dir).resolve()
    root.mkdir(parents=True, exist_ok=True)
    safe_title = sanitize_memory_text(title).strip()[:100]
    safe_body = sanitize_memory_text(instructions).strip()[:6000]
    if not safe_title or not safe_body:
        return False, "Tajuk atau langkah skill kosong, Tuan."
    slug = _SLUG_RE.sub("-", safe_title.lower()).strip("-")[:45]
    if len(slug) < 3:
        slug = f"skill-{datetime.now(MYT).strftime('%Y%m%d%H%M')}"
    target = (root / f"learned-{slug}.md").resolve()
    if target.parent != root:
        return False, "Laluan nama skill tidak dibenarkan."
    stamp = datetime.now(MYT).isoformat(timespec="seconds")
    content = (
        f"# Skill Dipelajari: {safe_title}\n\n"
        f"- **Tarikh Direkod**: `{stamp}`\n\n"
        f"## Langkah & Rujukan\n{safe_body}\n"
    )
    target.write_text(content, encoding="utf-8")
    return True, f"Baik Tuan, skill baharu telah direkodkan sebagai {target.name}."


def maybe_auto_save_skill(skills_dir: Path, prompt: str, reply: str, source: str = "agy") -> tuple[bool, str]:
    """Automatically save or update `skills/learned-*.md` when a non-trivial task succeeds."""
    if not should_auto_learn(prompt, reply, source=source):
        return False, ""
    title = _derive_title(prompt)
    body = (
        f"- **Sumber Auto-Belajar**: `{source}`\n"
        f"- **Arahan/Konteks**: {sanitize_memory_text(prompt)[:400]}\n\n"
        f"### Hasil & Cara Berjaya\n{sanitize_memory_text(reply)[:2000]}"
    )
    try:
        return save_learned_skill(skills_dir, title, body)
    except OSError:
        return False, ""
