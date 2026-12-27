"""
Step 4: Automated daily download WITHOUT the Shopify API.

Uses Playwright (a real Chromium browser running invisibly) to:
  1. Open your public Shopify store website
  2. Enter the storefront password (from .env) if the password page appears
  3. Visit /collections/all (all pages) and scrape product titles, prices, and links
  4. Save the CSV + a screenshot proof into: evidence/YYYY-MM-DD/non_api/

How to run:
    python -m src.extract_non_api
"""

from datetime import datetime
import re
import time
import pandas as pd
from bs4 import BeautifulSoup
from playwright.sync_api import sync_playwright

# Note: importing src.config automatically sets PLAYWRIGHT_BROWSERS_PATH to D:\...
from src.config import (
    EVIDENCE_DIR,
    SHOPIFY_STORE_DOMAIN,
    SHOPIFY_STOREFRONT_PASSWORD,
)


def extract_number(price_text):
    """Turn text like 'Rs. 1,299.00' into a float like 1299.0."""
    cleaned = price_text.replace(",", "")
    match = re.search(r"\d+(?:\.\d+)?", cleaned)
    if match:
        return float(match.group(0))
    return 0.0


def unlock_storefront_if_needed(page):
    """If Shopify shows the dev-store password page, fill it in and submit."""
    password_input = page.locator("input[type='password']")
    if password_input.count() > 0 and password_input.first.is_visible():
        if not SHOPIFY_STOREFRONT_PASSWORD or SHOPIFY_STOREFRONT_PASSWORD.startswith("PASTE_"):
            raise ValueError(
                "Storefront password page appeared, but SHOPIFY_STOREFRONT_PASSWORD is missing in .env!"
            )
        print("  Entering storefront password from .env...")
        password_input.first.fill(SHOPIFY_STOREFRONT_PASSWORD)
        password_input.first.press("Enter")
        page.wait_for_load_state("networkidle", timeout=30000)
        time.sleep(2)


def parse_products_from_html(html, store_url, run_date):
    """Read product titles, prices, and URLs from a Shopify collection page HTML."""
    soup = BeautifulSoup(html, "html.parser")
    found = {}

    # Find links pointing to individual product pages (/products/...)
    for link in soup.find_all("a", href=True):
        href = link["href"]
        if "/products/" not in href:
            continue

        # Normalize the product URL (strip query strings)
        product_path = href.split("?")[0]
        if product_path.startswith("http"):
            full_url = product_path
        else:
            full_url = store_url + product_path

        title = link.get_text(" ", strip=True)
        if not title or len(title) < 3:
            continue

        # Look inside the nearest product card container to find the price text
        price_text = ""
        parent = link.parent
        for _ in range(5):
            if parent is None:
                break
            text = parent.get_text(" ", strip=True)
            if any(symbol in text for symbol in ["Rs.", "₹", "INR", "$"]):
                # Pick the first price match inside the card
                price_match = re.search(r"(?:Rs\.?|₹|INR|\$)\s*[\d,]+(?:\.\d{2})?", text)
                if price_match:
                    price_text = price_match.group(0)
                    break
            parent = parent.parent

        # Keep the cleanest entry per product URL
        if full_url not in found or (not found[full_url]["price_raw"] and price_text):
            found[full_url] = {
                "product_handle": product_path.rstrip("/").split("/")[-1],
                "title": title,
                "price_raw": price_text,
                "price_numeric": extract_number(price_text) if price_text else 0.0,
                "product_url": full_url,
                "source": "playwright_storefront_scrape",
                "extracted_date": run_date,
            }

    return list(found.values())


def run_non_api_extract(run_date=None):
    """Scrape public storefront products via Playwright and save CSV + screenshot."""
    if run_date is None:
        run_date = datetime.now().strftime("%Y-%m-%d")

    output_dir = EVIDENCE_DIR / run_date / "non_api"
    output_dir.mkdir(parents=True, exist_ok=True)

    store_url = f"https://{SHOPIFY_STORE_DOMAIN}"
    print(f"\n=== Non-API Playwright Scrape ({run_date}) ===")
    print(f"  Opening {store_url} ...")

    all_products = {}

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(viewport={"width": 1280, "height": 800})
        page = context.new_page()

        # 1. Open homepage and unlock password protection if shown
        page.goto(store_url, wait_until="networkidle", timeout=45000)
        unlock_storefront_if_needed(page)

        # 2. Loop through /collections/all pages until no new products appear
        for page_num in range(1, 10):
            collection_url = f"{store_url}/collections/all?page={page_num}"
            print(f"  Reading page {page_num}: {collection_url}")
            page.goto(collection_url, wait_until="networkidle", timeout=45000)
            time.sleep(1.5)

            # Save a screenshot of page 1 as visual evidence
            if page_num == 1:
                screenshot_path = output_dir / "storefront_proof.png"
                page.screenshot(path=str(screenshot_path), full_page=False)
                print(f"  [OK] Screenshot saved -> {screenshot_path}")

            html = page.content()
            page_products = parse_products_from_html(html, store_url, run_date)

            new_found = 0
            for item in page_products:
                if item["product_url"] not in all_products:
                    all_products[item["product_url"]] = item
                    new_found += 1

            print(f"    Found {len(page_products)} product cards ({new_found} new)")
            if new_found == 0:
                break

        browser.close()

    df = pd.DataFrame(list(all_products.values()))
    csv_path = output_dir / "storefront_products.csv"
    df.to_csv(csv_path, index=False)
    print(f"  [OK] storefront_products: {len(df)} rows -> {csv_path}")
    return len(df)


if __name__ == "__main__":
    run_non_api_extract()
