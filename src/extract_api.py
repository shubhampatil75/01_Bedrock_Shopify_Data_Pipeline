"""
Step 3: Pull data from your Shopify Admin API and save dated CSV files.

Saves 4 CSV files into: evidence/YYYY-MM-DD/api/
  - products.csv
  - customers.csv
  - orders.csv
  - line_items.csv

How to run:
    python -m src.extract_api
"""

from datetime import datetime
import pandas as pd

from src.config import EVIDENCE_DIR
from src.shopify_client import api_get_all


def clean_products(raw_products, run_date):
    """Turn Shopify products JSON into simple flat rows."""
    rows = []
    for p in raw_products:
        # Each product in our store has a main variant (price & SKU)
        variant = p["variants"][0] if p.get("variants") else {}
        rows.append({
            "product_id": p["id"],
            "title": p.get("title", ""),
            "product_type": p.get("product_type", ""),
            "vendor": p.get("vendor", ""),
            "status": p.get("status", ""),
            "variant_id": variant.get("id", ""),
            "sku": variant.get("sku", ""),
            "price": float(variant.get("price", 0) or 0),
            "created_at": p.get("created_at", ""),
            "updated_at": p.get("updated_at", ""),
            "extracted_date": run_date,
        })
    return pd.DataFrame(rows)


def clean_customers(raw_customers, run_date):
    """Turn Shopify customers JSON into simple flat rows."""
    rows = []
    for c in raw_customers:
        address = c.get("default_address") or {}
        rows.append({
            "customer_id": c["id"],
            "first_name": c.get("first_name", ""),
            "last_name": c.get("last_name", ""),
            "email": c.get("email", ""),
            "city": address.get("city", ""),
            "province": address.get("province", ""),
            "country": address.get("country", ""),
            "orders_count": int(c.get("orders_count", 0) or 0),
            "total_spent": float(c.get("total_spent", 0) or 0),
            "created_at": c.get("created_at", ""),
            "updated_at": c.get("updated_at", ""),
            "extracted_date": run_date,
        })
    return pd.DataFrame(rows)


def clean_orders_and_items(raw_orders, run_date):
    """Split Shopify orders JSON into orders.csv and line_items.csv."""
    order_rows = []
    item_rows = []

    for o in raw_orders:
        customer = o.get("customer") or {}
        order_rows.append({
            "order_id": o["id"],
            "order_name": o.get("name", ""),
            "customer_id": customer.get("id", ""),
            "created_at": o.get("created_at", ""),
            "updated_at": o.get("updated_at", ""),
            "processed_at": o.get("processed_at", ""),
            "currency": o.get("currency", ""),
            "subtotal_price": float(o.get("subtotal_price", 0) or 0),
            "total_discounts": float(o.get("total_discounts", 0) or 0),
            "total_tax": float(o.get("total_tax", 0) or 0),
            "total_price": float(o.get("total_price", 0) or 0),
            "financial_status": o.get("financial_status", ""),
            "fulfillment_status": o.get("fulfillment_status") or "unfulfilled",
            "note": o.get("note") or "",
            "extracted_date": run_date,
        })

        for item in o.get("line_items", []):
            item_rows.append({
                "line_item_id": item["id"],
                "order_id": o["id"],
                "product_id": item.get("product_id", ""),
                "variant_id": item.get("variant_id", ""),
                "title": item.get("title", ""),
                "sku": item.get("sku", ""),
                "vendor": item.get("vendor", ""),
                "quantity": int(item.get("quantity", 0) or 0),
                "price": float(item.get("price", 0) or 0),
                "total_discount": float(item.get("total_discount", 0) or 0),
                "order_updated_at": o.get("updated_at", ""),
                "extracted_date": run_date,
            })

    return pd.DataFrame(order_rows), pd.DataFrame(item_rows)


def run_extract(run_date=None):
    """Download all 4 tables from Shopify Admin API and save as CSV."""
    if run_date is None:
        run_date = datetime.now().strftime("%Y-%m-%d")

    output_dir = EVIDENCE_DIR / run_date / "api"
    output_dir.mkdir(parents=True, exist_ok=True)

    print(f"\n=== API Extraction ({run_date}) ===")

    # 1. Fetch from Shopify Admin API
    raw_products = api_get_all("products.json", "products")
    raw_customers = api_get_all("customers.json", "customers")
    raw_orders = api_get_all("orders.json", "orders", params={"status": "any"})

    # 2. Convert JSON into clean tables
    products_df = clean_products(raw_products, run_date)
    customers_df = clean_customers(raw_customers, run_date)
    orders_df, items_df = clean_orders_and_items(raw_orders, run_date)

    # 3. Save as CSV files in the dated folder
    tables = {
        "products": products_df,
        "customers": customers_df,
        "orders": orders_df,
        "line_items": items_df,
    }

    counts = {}
    for name, df in tables.items():
        csv_path = output_dir / f"{name}.csv"
        df.to_csv(csv_path, index=False)
        counts[name] = len(df)
        print(f"  [OK] {name:<12}: {len(df):>4} rows -> {csv_path}")

    return counts


if __name__ == "__main__":
    run_extract()
