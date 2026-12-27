"""
Quick connection check for your Shopify Development Store.

Run from the project root folder:
    python -m src.test_shopify_connection
"""

import requests

from src.config import SHOPIFY_API_VERSION, SHOPIFY_STORE_DOMAIN
from src.shopify_auth import get_admin_base_url, get_auth_headers


def main() -> None:
    print("Checking Shopify Admin API connection...")
    print(f"Store domain : {SHOPIFY_STORE_DOMAIN}")
    print(f"API version  : {SHOPIFY_API_VERSION}")

    headers = get_auth_headers()
    base_url = get_admin_base_url()
    print("[OK] Access token generated via Client Credentials Grant!")

    # 1. Basic shop info
    shop_resp = requests.get(f"{base_url}/shop.json", headers=headers, timeout=30)
    if shop_resp.status_code != 200:
        print(f"[FAIL] /shop.json returned HTTP {shop_resp.status_code}: {shop_resp.text}")
        return

    shop = shop_resp.json()["shop"]
    print(f"[OK] Connected to store: '{shop['name']}' (currency: {shop['currency']}, timezone: {shop['iana_timezone']})")

    # 2. Check read access for products, customers, and orders
    checks = [
        ("products", f"{base_url}/products/count.json"),
        ("customers", f"{base_url}/customers/count.json"),
        ("orders", f"{base_url}/orders/count.json?status=any"),
    ]
    for label, url in checks:
        resp = requests.get(url, headers=headers, timeout=30)
        if resp.status_code == 200:
            count = resp.json().get("count", 0)
            print(f"[OK] {label.capitalize():<10}: accessible (current count = {count})")
        else:
            print(f"[WARN] {label.capitalize():<10}: HTTP {resp.status_code} -> {resp.text}")

    print("\nShopify connection check complete!")


if __name__ == "__main__":
    main()
