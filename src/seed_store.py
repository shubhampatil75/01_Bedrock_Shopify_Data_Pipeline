"""
Creates fake (synthetic) demo data in your Shopify store:
  - 30 products (INR prices across 5 categories)
  - 60 customers (fake @example.com emails, no real personal data!)
  - 150 orders spread over the last 45 days (with repeat customers)

Safe to re-run:
  - Skips products and customers that already exist
  - Only adds the missing orders needed to reach the target number

How to run:
  Quick test (5 orders):  python -m src.seed_store 5
  Full seed (150 orders): python -m src.seed_store 150
"""

import random
import sys
import time
from datetime import datetime, timedelta, timezone
from faker import Faker

from src.shopify_client import api_get, api_get_all, api_post

# --- Easy settings you can change ---
TARGET_CUSTOMERS = 60
TARGET_ORDERS = 150
SECONDS_BETWEEN_ORDERS = 12.5  # Dev stores allow ~5 orders/minute

# Keep random choices consistent every run
random.seed(42)
fake = Faker("en_IN")
Faker.seed(42)

# Each product = (title, category, brand/vendor, price_in_INR, sku)
PRODUCTS = [
    ("Wireless Ergonomic Mouse", "Electronics", "VoltEdge", 1299, "VE-MOU-001"),
    ("Mechanical Keyboard Compact", "Electronics", "VoltEdge", 3499, "VE-KEY-002"),
    ("USB-C 65W Fast Charger", "Electronics", "ChargeLab", 1699, "CL-CHG-003"),
    ("Braided USB-C Cable 2m", "Electronics", "ChargeLab", 499, "CL-CBL-004"),
    ("Bluetooth Desk Speaker", "Electronics", "SoundNest", 2499, "SN-SPK-005"),
    ("Noise Isolating Earbuds", "Electronics", "SoundNest", 1899, "SN-EAR-006"),
    ("Insulated Steel Bottle 1L", "Home & Kitchen", "PureCarry", 899, "PC-BTL-007"),
    ("Ceramic Coffee Mug 350ml", "Home & Kitchen", "BrewCraft", 449, "BC-MUG-008"),
    ("French Press Coffee Maker", "Home & Kitchen", "BrewCraft", 1599, "BC-FRP-009"),
    ("Bamboo Desk Organizer", "Home & Kitchen", "NeatSpace", 1199, "NS-ORG-010"),
    ("LED Warm Study Lamp", "Home & Kitchen", "BrightNest", 1399, "BN-LMP-011"),
    ("Stainless Lunch Box Set", "Home & Kitchen", "PureCarry", 1099, "PC-LCH-012"),
    ("Anti-Slip Yoga Mat 6mm", "Fitness", "FlexCore", 1299, "FC-YGM-013"),
    ("Resistance Band Kit (5pc)", "Fitness", "FlexCore", 799, "FC-RBK-014"),
    ("Adjustable Jump Rope", "Fitness", "PulseFit", 549, "PF-JMP-015"),
    ("Foam Roller Muscle Recovery", "Fitness", "PulseFit", 1149, "PF-FMR-016"),
    ("Microfiber Gym Towel", "Fitness", "FlexCore", 399, "FC-TWL-017"),
    ("Sports Shaker Bottle 700ml", "Fitness", "PulseFit", 499, "PF-SHK-018"),
    ("Dotted Hardcover Notebook A5", "Stationery", "PaperTrail", 499, "PT-NBK-019"),
    ("Gel Ink Pen Pack (10pc)", "Stationery", "PaperTrail", 349, "PT-PEN-020"),
    ("Daily Productivity Planner", "Stationery", "PaperTrail", 799, "PT-PLN-021"),
    ("Magnetic Weekly Desk Board", "Stationery", "NeatSpace", 999, "NS-WBD-022"),
    ("Pastel Highlighter Set (6pc)", "Stationery", "PaperTrail", 299, "PT-HLT-023"),
    ("Eco Kraft Sticky Notes Pack", "Stationery", "NeatSpace", 249, "NS-STK-024"),
    ("Minimal Laptop Sleeve 14in", "Accessories", "UrbanCarry", 1499, "UC-SLV-025"),
    ("Everyday Commuter Backpack", "Accessories", "UrbanCarry", 2799, "UC-BPK-026"),
    ("RFID Slim Card Wallet", "Accessories", "UrbanCarry", 899, "UC-WLT-027"),
    ("Tech Cable Travel Pouch", "Accessories", "UrbanCarry", 749, "UC-PCH-028"),
    ("Adjustable Phone Desk Stand", "Accessories", "VoltEdge", 599, "VE-STD-029"),
    ("Microfiber Screen Cleaning Kit", "Accessories", "VoltEdge", 349, "VE-CLN-030"),
]

CITIES = [
    ("Mumbai", "Maharashtra", "400001"),
    ("Pune", "Maharashtra", "411001"),
    ("Bengaluru", "Karnataka", "560001"),
    ("Hyderabad", "Telangana", "500001"),
    ("Delhi", "Delhi", "110001"),
    ("Chennai", "Tamil Nadu", "600001"),
    ("Ahmedabad", "Gujarat", "380001"),
    ("Jaipur", "Rajasthan", "302001"),
]


def create_products():
    """Step 1: Create 30 products (skip any that already exist)."""
    print("\n--- Step 1 of 3: Creating Products ---")
    existing_products = api_get_all("products.json", "products")

    # Remember product titles we already have so we don't duplicate them
    existing_titles = set()
    for p in existing_products:
        existing_titles.add(p["title"])

    all_products = list(existing_products)
    new_count = 0

    for title, category, vendor, price, sku in PRODUCTS:
        if title in existing_titles:
            continue

        body = {
            "product": {
                "title": title,
                "body_html": f"<p>{title} by {vendor} ({category}).</p>",
                "vendor": vendor,
                "product_type": category,
                "status": "active",
                "variants": [
                    {
                        "price": f"{price:.2f}",
                        "sku": sku,
                        "inventory_management": None,
                    }
                ],
            }
        }
        result = api_post("products.json", body)
        all_products.append(result["product"])
        new_count += 1
        print(f"  Added product {new_count}: {title} (INR {price})")
        time.sleep(0.5)

    # Collect variant IDs (Shopify orders link to variant_id, not product_id)
    variant_ids = []
    for p in all_products:
        for v in p["variants"]:
            variant_ids.append(v["id"])

    print(f"Products done! Total: {len(all_products)} (new: {new_count})")
    return variant_ids


def create_customers(target_count):
    """Step 2: Create fake @example.com customers (skip existing emails)."""
    print("\n--- Step 2 of 3: Creating Customers ---")
    existing_customers = api_get_all("customers.json", "customers")

    existing_emails = set()
    for c in existing_customers:
        if c.get("email"):
            existing_emails.add(c["email"].lower())

    all_customers = list(existing_customers)
    new_count = 0
    number = 1

    while len(all_customers) < target_count:
        first_name = fake.first_name()
        last_name = fake.last_name()
        email = f"{first_name}.{last_name}.{number}@example.com".lower().replace(" ", "")
        number += 1

        if email in existing_emails:
            continue

        city, state, pincode = random.choice(CITIES)
        body = {
            "customer": {
                "first_name": first_name,
                "last_name": last_name,
                "email": email,
                "verified_email": True,
                "send_email_welcome": False,
                "addresses": [
                    {
                        "address1": f"{random.randint(10, 300)} Main Road",
                        "city": city,
                        "province": state,
                        "zip": pincode,
                        "country": "India",
                    }
                ],
            }
        }
        result = api_post("customers.json", body)
        all_customers.append(result["customer"])
        existing_emails.add(email)
        new_count += 1

        if new_count % 10 == 0 or len(all_customers) == target_count:
            print(f"  Total customers: {len(all_customers)}/{target_count}")
        time.sleep(0.5)

    print(f"Customers done! Total: {len(all_customers)} (new: {new_count})")
    return all_customers


def pick_customer(customers):
    """
    Pick a customer for an order.
    About 70% of orders go to the first 40% of customers,
    so our dashboard shows realistic repeat buyers!
    """
    repeat_group_size = max(1, int(len(customers) * 0.4))
    if random.random() < 0.7:
        return random.choice(customers[:repeat_group_size])
    return random.choice(customers)


def create_orders(customers, variant_ids, target_orders):
    """Step 3: Create orders spread over the last 45 days."""
    print("\n--- Step 3 of 3: Creating Orders ---")
    current_orders = api_get("orders/count.json", params={"status": "any"})["count"]
    to_create = target_orders - current_orders

    if to_create <= 0:
        print(f"Store already has {current_orders} orders (target was {target_orders}). Done!")
        return

    est_minutes = round((to_create * SECONDS_BETWEEN_ORDERS) / 60, 1)
    print(f"Current orders: {current_orders} | Adding: {to_create} (estimated time: ~{est_minutes} min)")

    today = datetime.now(timezone.utc)

    for i in range(1, to_create + 1):
        customer = pick_customer(customers)

        # Pick 1, 2, or 3 products for this order
        num_items = random.choice([1, 1, 2, 2, 3])
        chosen_variants = random.sample(variant_ids, k=min(num_items, len(variant_ids)))

        line_items = []
        for vid in chosen_variants:
            qty = random.choice([1, 1, 1, 2])
            line_items.append({"variant_id": vid, "quantity": qty})

        # Pick a random date within the last 45 days
        days_ago = random.randint(1, 45)
        order_date = today - timedelta(days=days_ago, hours=random.randint(0, 23))
        order_date_text = order_date.strftime("%Y-%m-%dT%H:%M:%SZ")

        # Most orders are paid; a few are pending or refunded
        status = random.choice(["paid", "paid", "paid", "paid", "paid", "pending", "refunded"])

        body = {
            "order": {
                "customer": {"id": customer["id"]},
                "line_items": line_items,
                "financial_status": status,
                "currency": "INR",
                "created_at": order_date_text,
                "processed_at": order_date_text,
                "send_receipt": False,
                "send_fulfillment_receipt": False,
                "inventory_behaviour": "bypass",
                "note": "Synthetic demo order for 01 Bedrock project",
            }
        }

        result = api_post("orders.json", body)
        order = result["order"]
        print(f"  [{i}/{to_create}] Order {order['name']} | {order_date_text[:10]} | INR {order['total_price']} | {status}")

        if i < to_create:
            time.sleep(SECONDS_BETWEEN_ORDERS)

    print(f"\nAll done! Your store now has {target_orders} orders.")


def main():
    # Optional: pass a custom order target like `python -m src.seed_store 5`
    if len(sys.argv) > 1:
        order_target = int(sys.argv[1])
    else:
        order_target = TARGET_ORDERS

    variant_ids = create_products()
    customers = create_customers(TARGET_CUSTOMERS)
    create_orders(customers, variant_ids, order_target)


if __name__ == "__main__":
    main()
