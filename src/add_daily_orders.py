"""
Run this once each day (Day 2, Day 3, Day 4...) to simulate daily store activity:
  1. Adds 4 new orders for today
  2. Updates 1 existing order's note (so BigQuery shows UPDATED rows too!)

How to run:
    python -m src.add_daily_orders
"""

import random
import time
from datetime import datetime, timezone

from src.shopify_client import api_get, api_get_all, api_post, api_put

ORDERS_TO_ADD = 4
SECONDS_BETWEEN_ORDERS = 12.5


def main():
    today_text = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    print(f"Adding {ORDERS_TO_ADD} daily orders for {today_text}...")

    # 1. Load products and customers so we can attach valid IDs to new orders
    products = api_get_all("products.json", "products")
    customers = api_get_all("customers.json", "customers")

    variant_ids = []
    for p in products:
        for v in p["variants"]:
            variant_ids.append(v["id"])

    if len(variant_ids) == 0 or len(customers) == 0:
        print("No products or customers found. Run `python -m src.seed_store` first!")
        return

    # 2. Create 4 new orders for today
    for i in range(1, ORDERS_TO_ADD + 1):
        customer = random.choice(customers)
        chosen = random.sample(variant_ids, k=random.choice([1, 2]))

        line_items = []
        for vid in chosen:
            line_items.append({"variant_id": vid, "quantity": random.choice([1, 2])})

        body = {
            "order": {
                "customer": {"id": customer["id"]},
                "line_items": line_items,
                "financial_status": "paid",
                "currency": "INR",
                "send_receipt": False,
                "send_fulfillment_receipt": False,
                "inventory_behaviour": "bypass",
                "note": f"Daily order created on {today_text}",
            }
        }
        order = api_post("orders.json", body)["order"]
        print(f"  [+{i}/{ORDERS_TO_ADD}] Created {order['name']} | INR {order['total_price']}")

        if i < ORDERS_TO_ADD:
            time.sleep(SECONDS_BETWEEN_ORDERS)

    # 3. Update 1 older order's note so our BigQuery loader logs an UPDATED row
    orders = api_get("orders.json", params={"status": "any", "limit": 10})["orders"]
    if len(orders) > 0:
        old_order = orders[-1]
        update_body = {
            "order": {
                "id": old_order["id"],
                "note": f"Order checked on {today_text}",
            }
        }
        updated = api_put(f"orders/{old_order['id']}.json", update_body)["order"]
        print(f"  [UPDATED] Order {updated['name']} note updated.")

    print("\nDaily store activity done!")


if __name__ == "__main__":
    main()
