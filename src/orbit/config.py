"""Shared runtime settings. Credentials are read only when Gemini is called."""

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ENV_FILE = ROOT / ".env"
SELECTION_FILE = ROOT / "selection.txt"
SECTIONS_FILE = ROOT / "sections.txt"
DATA_DIR = ROOT / "data"
ARTICLES_DIR = DATA_DIR / "articles"
INDEX_FILE = DATA_DIR / "index.json"

# Zendesk
ZENDESK_HOST = "support.optisigns.com"
LOCALE = "en-us"
PAGE_SIZE = 100
ARTICLES_URL = (
    f"https://{ZENDESK_HOST}/api/v2/help_center/{LOCALE}/articles.json"
    f"?per_page={PAGE_SIZE}"
)
SCRAPE_TIMEOUT_SECONDS = 30

# Gemini File Search
GEMINI_BASE = "https://generativelanguage.googleapis.com"
API_VERSION = "v1beta"
STORE_NAME = "orbit-support-en"
GEMINI_TIMEOUT_SECONDS = 60
POLL_ATTEMPTS = 60
POLL_INTERVAL_SECONDS = 2
ACTIVE_STATE = "STATE_ACTIVE"

# Keep the local word budget aligned with the Gemini upload configuration.
CHUNK_VERSION = 2
MAX_WORDS = 512
OVERLAP_WORDS = 0
CONTEXT_WORDS = 50  # Local prose overlap only, independent of Gemini uploads.

# A GET gets one initial attempt plus one retry per delay.
RETRY_DELAYS_SECONDS = (1, 2)
RETRY_STATUSES = (502, 503, 504)


def api_key() -> str:
    key = os.getenv("GEMINI_API_KEY") or os.getenv("API_KEY")
    if not key and ENV_FILE.is_file():
        for line in ENV_FILE.read_text(encoding="utf-8").splitlines():
            name, _, value = line.partition("=")
            if name.strip() == "GEMINI_API_KEY":
                key = value.strip().strip("\"'")
                break
    if not key:
        raise SystemExit("Missing GEMINI_API_KEY")
    return key
