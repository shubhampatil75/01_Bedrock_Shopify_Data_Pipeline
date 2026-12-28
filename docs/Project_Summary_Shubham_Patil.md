# Project Summary - 01 Bedrock Data & Automation Assignment

**Name:** Shubham Patil  
**Date:** 29 December 2026  
**Time Spent:** *(Update your final hours, e.g., ~9–10 hours over 4 days)*  
**GitHub Repo:** https://github.com/shubhampatil75/01_Bedrock_Shopify_Data_Pipeline  
**Dashboard:** https://datastudio.google.com/reporting/b549c234-8eb5-414b-8ba3-768c04e689e1

---

## What I Built

I built a simple, free daily data pipeline from a Shopify dev store to Google BigQuery and a 3-page Looker Studio dashboard.

1. **Shopify Dev Store & Fake Data**
   I made a free development store (`bedrock-shubham-demo`, currency INR, timezone `Asia/Kolkata`). Instead of typing data by hand, I wrote a small Python script (`src/seed_store.py`) to add **30 products**, **60 fake customers** (using `@example.com` emails so there is no real personal data), and **150 orders** spread over 45 days with repeat buyers. Each new day, `src/add_daily_orders.py` adds **4 new orders** and updates **1 old order note** so my loader has both new and changed rows to handle.

2. **Two Ways of Pulling Data (API and No API)**
   - **API (`src/extract_api.py`):** Pulls `products`, `customers`, `orders`, and `line_items` from the Shopify Admin API (`2026-10`) and saves them as CSV files in `evidence/YYYY-MM-DD/api/`.
   - **No API (`src/extract_non_api.py`):** Uses Playwright (headless Chromium) to open the store website, enter the storefront password from `.env`, go through `/collections/all`, save all 30 product titles and prices to CSV, and take a screenshot proof. I picked public storefront scraping instead of Admin CSV export because it runs cleanly without login/2FA popups or saved cookies breaking.

3. **Loading into BigQuery Without Duplicates**
   `src/load_bigquery.py` loads each day's CSVs into the free BigQuery Sandbox. It creates a short hash (MD5) for every row using its data columns (ignoring `extracted_date`). Then it compares each row against what is already in BigQuery:
   - If the ID is new -> counts as **New**
   - If the ID is already there but the hash changed -> counts as **Updated**
   - If the ID and hash match -> counts as **Skipped**

   All counts are saved to `evidence/run_summary.csv`. After loading, `src/data_quality.py` queries BigQuery to confirm there are **0 duplicate IDs**, **0 blank IDs**, and that row counts match the CSVs. Everything runs with one command: `python -m src.run_daily`.

4. **SQL Modeling & Dashboard**
   I wrote 3 SQL files (`sql/01_clean_views.sql`, `sql/02_star_schema.sql`, `sql/03_kpi_marts.sql`) to clean dates and numbers, label paid orders as **New** or **Returning**, compare API prices against scraped prices (**30/30 match**), and build summary views for my 3-page Looker Studio dashboard (Executive Overview, Products & Categories, and Customers & Data Quality Monitor).

   **Final Snapshot (4 consecutive days, 26–29 Dec 2026):** 30 products, 60 synthetic customers, 166 orders (120 paid, 24 pending, 22 refunded), 295 line items, ₹2,71,893 paid revenue, ₹2,265.77 AOV, 55.56% repeat-purchase rate (25 of 45 buying customers), **0 duplicate primary keys**, and **30/30** exact price matches between API and Playwright.

---

## Where I Got Stuck & How I Fixed It

1. **No static API token in Shopify Dev Dashboard:** New apps only give a Client ID and Client Secret instead of a fixed token. I added `src/shopify_auth.py` to request a temporary 24-hour token automatically using the Client Credentials flow.
2. **403 error on customers:** All 30 products worked, but reading/creating customers gave a `403 Forbidden` error. I had to open **Settings -> Protected customer data access** in the Shopify Dev Dashboard and turn on Level 1 plus Name, Email, and Address (no app review needed for dev stores).
3. **Speed limit (`429`) and order alert emails:** Creating orders too fast hit Shopify's dev-store limit (~5 orders/minute). I added a 12.5-second pause plus simple retry logic, and switched off **New order** under *Store Admin -> Settings -> Notifications -> Staff notifications*.
4. **BigQuery Sandbox blocks `MERGE`:** The free Sandbox has no billing account, so `MERGE`, `UPDATE`, and `DELETE` fail with `billingNotEnabled`. I handled the New/Updated/Skipped check in Python and wrote the clean table back using a free `WRITE_TRUNCATE` load job. I also saved an example `MERGE` query in `sql/04_optional_merge_pattern.sql` for reference.
5. **All line charts showed only 1 date:** At first, my Revenue and AOV trend charts had just a single dot on `25 Dec 2026`. Checking `orders.csv` showed Shopify replaced `created_at` with the upload date while keeping our backdated dates inside `processed_at`. Switching `v_orders_clean` to `COALESCE(processed_at, created_at)` fixed both charts across 44 days.
6. **Run logs hidden by `.gitignore`:** My `*.log` rule accidentally ignored `evidence/*/pipeline_run.log`. I added `!evidence/**/*.log` so the daily logs show up in the repo.

---

## AI Tools Used

I used **Google Antigravity (Gemini)** as a learning and coding assistant throughout the project.
- Helped me understand the overall project workflow and how the data pipeline works, step by step.
- Supported me in writing and understanding Python scripts and BigQuery SQL views, explaining the code and helping me make it cleaner, simpler, and easier to read.
- Helped me understand and troubleshoot technical errors such as `403` Protected Customer Data, `429` rate limits, BigQuery Sandbox `MERGE` limitations, `created_at` vs. `processed_at` differences, and `.gitignore` hiding run logs.
- I independently performed the hands-on setup, code execution, testing, debugging, and dashboard development, while using Gemini to learn, understand concepts, and improve my coding skills.

All passwords and keys stayed locally inside `.env` and `credentials/`.

---

## What I Would Add Next

- Run `src/run_daily.py` automatically each morning using Windows Task Scheduler.
- Build a separate test dataset (200k+ synthetic Parquet orders) to practice BigQuery partitioning and clustering.
