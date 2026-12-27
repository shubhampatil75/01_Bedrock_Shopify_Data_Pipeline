"""
Central project settings loader.
Reads private settings from .env and defines clean folder paths.
"""

from pathlib import Path
import os
from dotenv import load_dotenv

# Project root folder: ...\01_Bedrock_Shopify_Data_Pipeline
PROJECT_ROOT = Path(__file__).resolve().parent.parent

# Load variables from .env (kept private and ignored by git)
ENV_FILE = PROJECT_ROOT / ".env"
load_dotenv(dotenv_path=ENV_FILE)

# Automatically point Playwright to the local D: drive browser folder if present
LOCAL_PLAYWRIGHT_DIR = PROJECT_ROOT / ".playwright-browsers"
if LOCAL_PLAYWRIGHT_DIR.exists():
    os.environ.setdefault("PLAYWRIGHT_BROWSERS_PATH", str(LOCAL_PLAYWRIGHT_DIR))

# Common project directories
DATA_DIR = PROJECT_ROOT / "data"
RAW_DATA_DIR = DATA_DIR / "raw"
EVIDENCE_DIR = PROJECT_ROOT / "evidence"
SQL_DIR = PROJECT_ROOT / "sql"
CREDENTIALS_DIR = PROJECT_ROOT / "credentials"

# Shopify settings
SHOPIFY_STORE_DOMAIN = (
    os.getenv("SHOPIFY_STORE_DOMAIN", "")
    .strip()
    .replace("https://", "")
    .replace("http://", "")
    .rstrip("/")
)
SHOPIFY_CLIENT_ID = os.getenv("SHOPIFY_CLIENT_ID", "").strip()
SHOPIFY_CLIENT_SECRET = os.getenv("SHOPIFY_CLIENT_SECRET", "").strip()
SHOPIFY_STOREFRONT_PASSWORD = os.getenv("SHOPIFY_STOREFRONT_PASSWORD", "").strip()
SHOPIFY_API_VERSION = os.getenv("SHOPIFY_API_VERSION", "2026-10").strip()

# BigQuery settings
GCP_PROJECT_ID = os.getenv("GCP_PROJECT_ID", "").strip()
BQ_DATASET = os.getenv("BQ_DATASET", "shopify_data").strip()
GOOGLE_APPLICATION_CREDENTIALS = os.getenv(
    "GOOGLE_APPLICATION_CREDENTIALS", "credentials/bigquery-key.json"
).strip()


def require_shopify_credentials() -> None:
    """Stop with a clear message if Shopify values in .env are still missing."""
    required = {
        "SHOPIFY_STORE_DOMAIN": SHOPIFY_STORE_DOMAIN,
        "SHOPIFY_CLIENT_ID": SHOPIFY_CLIENT_ID,
        "SHOPIFY_CLIENT_SECRET": SHOPIFY_CLIENT_SECRET,
    }
    missing = [
        name
        for name, value in required.items()
        if not value or value.startswith("PASTE_YOUR_") or value.startswith("your")
    ]
    if missing:
        raise ValueError(
            f"Missing or placeholder values in {ENV_FILE}: {', '.join(missing)}.\n"
            "Open .env in VS Code, paste your real Shopify values, and press Ctrl+S."
        )
