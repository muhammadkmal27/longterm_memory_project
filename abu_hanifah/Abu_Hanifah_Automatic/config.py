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

