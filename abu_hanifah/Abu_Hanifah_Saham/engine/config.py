"""Configuration settings for Abu Hanifah Saham AI Screener."""

from pathlib import Path

# Base directories
BASE_DIR = Path(__file__).resolve().parent.parent
PROFILE_DIR = BASE_DIR / "browser_profile"
SNAPSHOT_DIR = BASE_DIR / "chart_snapshots"
SNAPSHOT_DIR.mkdir(parents=True, exist_ok=True)
PROFILE_DIR.mkdir(parents=True, exist_ok=True)

# URL Endpoints
KLSE_BASE_URL = "https://www.klsescreener.com"
KLSE_CHART_URL = "https://www.klsescreener.com/v2/charting/chart"
KLSE_SCREENER_URL = "https://www.klsescreener.com/v2/screener"
TV_BASE_URL = "https://www.tradingview.com"
TV_CHART_URL = "https://www.tradingview.com/chart/"
PAPER_ACCOUNT_NAME = "Stock Paper Trade BBMTF"

# Browser & Viewport settings (High Resolution for clear chart indicators)
VIEWPORT_WIDTH = 1920
VIEWPORT_HEIGHT = 1080
PAGE_TIMEOUT_MS = 35000
CHART_RENDER_WAIT_SEC = 4

# Alert Configuration
ENABLE_AUDIO_ALERT = True
ALERT_COOLDOWN_MINUTES = 15
