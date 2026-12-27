# One-Page Write-Up — Data & Automation Intern Assignment (01 Bedrock)

**Author:** Shubham Patil  
**Submission Date:** *(Update before sending — deadline: Sunday, 3 January 2027)*  
**Total Time Spent:** *(Update final estimate, e.g., ~8–10 hours spread across 4 days)*  
**Repository:** https://github.com/shubhampatil75/01_Bedrock_Shopify_Data_Pipeline  
**Dashboard:** https://datastudio.google.com/reporting/b549c234-8eb5-414b-8ba3-768c04e689e1

---

## 1. My Approach

My goal was to build a clean, beginner-friendly, **fully reproducible** end-to-end pipeline using free-tier tools and zero paid cloud services:

1. **Shopify Dev Store & Synthetic Data:** I created a free development store (`bedrock-shubham-demo`, INR, `Asia/Kolkata`) and wrote a resumable Python seeding script (`src/seed_store.py`) to populate **30 products**, **60 synthetic customers** (`@example.com`, no real PII), and **150 backdated orders** with intentional repeat-buyer patterns. Each subsequent day, `src/add_daily_orders.py` adds 4 fresh orders and updates 1 existing order note so incremental updates are genuinely exercised.
2. **Dual Extraction (API + Non-API):**
   - **API (`src/extract_api.py`):** Pulls `products`, `customers`, `orders`, and `line_items` using Shopify's Admin REST API (`2026-10`) with cursor pagination and automatic `HTTP 429` retries.
   - **Non-API (`src/extract_non_api.py`):** Uses headless **Playwright** to unlock the password-protected storefront, paginate through `/collections/all`, scrape all 30 product titles and prices, and save a screenshot proof (`storefront_proof.png`). I chose public storefront scraping over Admin CSV export because it runs reliably unattended without fragile admin session cookies or 2FA interruptions.
3. **Sandbox-Safe BigQuery Loading & DQ (`src/load_bigquery.py`, `src/data_quality.py`):** To guarantee idempotency across consecutive daily runs, each row receives an MD5 `row_hash` across its business columns (excluding `extracted_date`). Comparing incoming rows against BigQuery classifies every row as **New**, **Updated**, or **Skipped**, logs counts to `evidence/run_summary.csv`, and validates `duplicate_pks = 0` and `blank_pks = 0`.
4. **SQL Modeling & Dashboard (`sql/01..03*.sql`):** Clean views cast dates/numbers safely, label paid orders as **New** vs **Returning** using `ROW_NUMBER()`, reconcile API vs Playwright prices (**30/30 exact matches**), and feed KPI marts for Revenue over Time, AOV, Top Products, New vs Returning Customers, and Repeat-Purchase Rate (58.97% on Day 1).

---

## 2. Where I Got Stuck & How I Solved It

1. **Shopify Dev Dashboard Auth (no static `shpat_` token):** Modern Dev Dashboard apps no longer display a permanent Admin API token. I implemented the **Client Credentials Grant** (`POST /admin/oauth/access_token`) in `src/shopify_auth.py` to fetch a 24-hour token programmatically from `.env`.
2. **`403 Forbidden` on `/customers.json`:** Creating all 30 products worked, but reading/creating customers failed with `403`. In the new Dev Dashboard, I found **Settings → Protected customer data access** and enabled Level 1 (Customer data) plus Name, Email, and Address fields (leaving Phone off). Dev stores unlock immediately without app review.
3. **Shopify Dev Store Rate Limit (~5 orders/min) & Notification Emails:** Order creation triggered `HTTP 429` throttling. I capped live seeding at 150 orders with a `12.5s` delay plus automatic retry logic, and toggled off **New order** under *Store Admin → Settings → Notifications → Staff notifications* to stop test-order alert emails.
4. **BigQuery Sandbox Blocks DML (`MERGE`/`UPDATE`/`DELETE`):** Free BigQuery Sandbox returns `billingNotEnabled` for DML statements. Instead of enabling billing, I implemented the idempotent upsert check in Python using MD5 `row_hash` and wrote the deduplicated table via free `WRITE_TRUNCATE` load jobs — while documenting the standard SQL `MERGE` query in `sql/04_optional_merge_pattern.sql` as a production upgrade path.
5. **Shopify `created_at` vs `processed_at` on Time-Series Charts:** Initially my Looker Studio trend charts collapsed onto a single date (`2026-12-25`). Inspecting `orders.csv` revealed that Shopify's REST API overwrites `created_at` with the API call timestamp while preserving `processed_at` across all 44 days (`2026-11-10` to `2026-12-24`). Updating `v_orders_clean` to `COALESCE(SAFE.TIMESTAMP(processed_at), SAFE.TIMESTAMP(created_at))` immediately restored the full 44-day revenue and AOV trends.

---

## 3. How I Used AI Tools

I used **Google Antigravity (Gemini)** as a step-by-step coding partner and mentor:
- Planned the beginner-friendly architecture, folder structure, and consecutive-day run schedule.
- Guided me through the updated 2026 Shopify Dev Dashboard UI, Protected Customer Data settings, and free BigQuery Sandbox setup.
- Helped write clean, readable, well-commented Python scripts and BigQuery SQL models (which I reviewed, simplified to beginner-level style, and tested step by step).
- Helped diagnose errors (`403 Forbidden`, `429` rate limits, Sandbox DML limits) and draft documentation.

All credentials stayed strictly on my local machine in `.env` and `credentials/` (blocked by `.gitignore`), and every script run, row count, and SQL view was executed and verified by me against my live Shopify store and BigQuery project.

---

## 4. What I Would Improve Next

- Schedule `src/run_daily.py` via Windows Task Scheduler or GitHub Actions for hands-off daily execution.
- Add a separate synthetic **scale benchmark** (200k+ Parquet orders in a separate BigQuery dataset) to test partitioning by `order_date`, clustering by `customer_id`, and query bytes-scanned savings.
