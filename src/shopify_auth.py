"""
Shopify Dev Dashboard authentication helper.

Uses the Client Credentials Grant (required for apps created in Shopify's
Dev Dashboard) to exchange CLIENT_ID + CLIENT_SECRET for a temporary
Admin API access token (~24 hours lifetime).
"""

import time
import requests

from src.config import (
    SHOPIFY_API_VERSION,
    SHOPIFY_CLIENT_ID,
    SHOPIFY_CLIENT_SECRET,
    SHOPIFY_STORE_DOMAIN,
    require_shopify_credentials,
)

# Simple in-memory cache so we don't request a new token on every API call
_cached_token: str | None = None
_token_expires_at: float = 0.0


def get_access_token(force_refresh: bool = False) -> str:
    """Return a valid Shopify Admin API access token."""
    global _cached_token, _token_expires_at

    require_shopify_credentials()

    # Reuse token if it still has at least 5 minutes left
    if not force_refresh and _cached_token and time.time() < (_token_expires_at - 300):
        return _cached_token

    token_url = f"https://{SHOPIFY_STORE_DOMAIN}/admin/oauth/access_token"
    payload = {
        "client_id": SHOPIFY_CLIENT_ID,
        "client_secret": SHOPIFY_CLIENT_SECRET,
        "grant_type": "client_credentials",
    }

    response = requests.post(token_url, json=payload, timeout=30)
    if response.status_code != 200:
        raise RuntimeError(
            f"Failed to get Shopify access token (HTTP {response.status_code}).\n"
            f"URL: {token_url}\n"
            f"Response: {response.text}\n"
            "Double-check SHOPIFY_STORE_DOMAIN, SHOPIFY_CLIENT_ID, SHOPIFY_CLIENT_SECRET "
            "in .env, and confirm the app is installed on your store."
        )

    data = response.json()
    _cached_token = data["access_token"]
    expires_in = int(data.get("expires_in", 86400))
    _token_expires_at = time.time() + expires_in
    return _cached_token


def get_admin_base_url() -> str:
    """Return the versioned Shopify Admin REST API base URL."""
    require_shopify_credentials()
    return f"https://{SHOPIFY_STORE_DOMAIN}/admin/api/{SHOPIFY_API_VERSION}"


def get_auth_headers() -> dict[str, str]:
    """Return HTTP headers containing a valid Admin API token."""
    return {
        "X-Shopify-Access-Token": get_access_token(),
        "Content-Type": "application/json",
    }
