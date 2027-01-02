"""Configuration settings for Abu Hanifah Automatic Threads Poster."""

import os
from pathlib import Path

# Base directories
BASE_DIR = Path(__file__).resolve().parent
PROFILE_DIR = BASE_DIR / "threads_profile"
HISTORY_FILE = BASE_DIR / "posts_history.json"
LOG_FILE = BASE_DIR / "bot_activity.log"

# Target Marketing Website
TARGET_URL = "http://bijakenglish.imat.my/"
THREADS_URL = "https://www.threads.com"

# Preferred Chrome installation path on Windows
CHROME_EXECUTABLE = r"C:\Program Files\Google\Chrome\Application\chrome.exe"

# Schedule settings (1 Hour = 60 minutes)
POST_INTERVAL_MINUTES = 60
POST_INTERVAL_JITTER_MINUTES = 5  # Random jitter between -5 to +5 minutes

# Browser behavior settings
PAGE_TIMEOUT_MS = 45000
TYPING_DELAY_MS = 25
HEADLESS_MODE = True  # True = Chrome berjalan di latar belakang tanpa kacau skrin

# ============================================================
# Kempen Threads 2.0 — Fasa 1: Auto-Like (AI curation)
# ============================================================
ENGAGEMENT_FILE = BASE_DIR / "engagement_history.json"
ENGAGEMENT_LOG_FILE = BASE_DIR / "engagement_activity.log"

# Carian berputar setiap pusingan (Bahasa Melayu — sasaran pengguna Malaysia)
LIKE_QUERIES = [
    "nak cari kelas english",
    "kelas english dewasa",
    "macam mana nak praktis english",
    "nak improve english",
    "belajar english sendiri",
    "nak fasih english",
    "cari kelas english",
    "praktis speaking english",
    "nak belajar english",
    "kelas english online",
    "cara ajar anak english",
    "anak belajar english",
]
LIKE_QUERIES_PER_RUN = 2          # bilangan carian setiap pusingan
LIKE_MAX_PER_RUN = 3              # had like setiap pusingan (elak spam)
LIKE_MAX_CANDIDATES_PER_QUERY = 15
LIKE_DELAY_MIN_SECONDS = 18       # jeda antara like (manusia sebenar)
LIKE_DELAY_MAX_SECONDS = 40
LIKE_SCROLL_ROUNDS = 2            # berapa kali scroll senarai carian
LIKE_INCLUDE_RECENT = True        # tambah carian "Recent" (post bertarikh harini sahaja)
LIKE_RECENT_PER_QUERY = 15        # had post hari ini setiap query (carian Recent)

# ============================================================
# Kempen Threads 2.0 — Fasa 2: Auto-Komen (selepas like)
# ============================================================
COMMENT_HISTORY_FILE = BASE_DIR / "comment_history.json"
COMMENT_LOG_FILE = BASE_DIR / "comment_activity.log"

# Copywriting tetap untuk semua komen (tiada AI — teks sama untuk setiap post)
COMMENT_TEXT = (
    "Try belajar pakai website saya... konsep saya buat adalah kena hafal ayat demi ayat... "
    "Mmg teori hafal ayat demi ayat ni lebih berkesan berbanding kita hafal word by word..... "
    "Ada juga seksyen video dan special 2 subtitle melayu dan english khas utk tambah vocarbulary... "
    "Harga murah2 jer RM50 setahun...\n\n"
    "Jemput singgah website:\n\n"
    "bijakenglish.imat.my"
)

COMMENT_MAX_PER_RUN = 3           # had komen setiap pusingan (0 = tanpa had)
COMMENT_DAILY_MAX = 0             # had komen setiap hari (0 = tanpa had; laptop ditutup pada malam)
COMMENT_DELAY_MIN_SECONDS = 240   # jeda rawak minimum antara komen (4 minit)
COMMENT_DELAY_MAX_SECONDS = 600   # jeda rawak maksimum antara komen (10 minit)
COMMENT_ACTIVE_HOURS = (0, 24)    # (0, 24) = tiada sekatan waktu (laptop ditutup pada malam)
# Tiada had cubaan untuk gagal SEMENTARA (rangkaian, butang Post, kotak komen): post
# dicuba semula setiap pusingan sehingga berjaya dikomen. Hanya post yang telah
# DIPADAM (commenter.POST_DELETED_STATUS) dilangkau kekal — lihat engagement_comment.py.

