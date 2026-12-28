# 01 Bedrock - Shopify Data & Automation Pipeline

An end-to-end e-commerce data pipeline built with **Python**, **Playwright**, **Google BigQuery Sandbox**, **SQL**, and **Looker Studio**.

**Live Dashboard:** [Open 3-Page Looker Studio Dashboard](https://datastudio.google.com/reporting/b549c234-8eb5-414b-8ba3-768c04e689e1)  
**Project Write-Up:** [Project_Summary_Shubham_Patil.md](docs/Project_Summary_Shubham_Patil.md)

> **Submission Note:** All customer data in this project is **100% synthetic** (`@example.com` emails generated with `Faker`). No real personal data, API secrets, or service-account keys are stored in this repository.

---

## Architecture

```mermaid
flowchart LR
    A["Shopify Dev Store\n(30 products, 60 customers, 150+ orders)"] --> B["Python Admin API Extract\n(src/extract_api.py)"]
    A --> C["Playwright Non-API Scrape\n(src/extract_non_api.py)"]
    B --> D["Dated Evidence Folder\n(evidence/YYYY-MM-DD/api/)"]
    C --> E["Dated Evidence Folder\n(evidence/YYYY-MM-DD/non_api/)"]
    D --> F["BigQuery Sandbox Loader\n(src/load_bigquery.py)"]
    E --> F
    F --> G["Data Quality Checks\n(src/data_quality.py)"]
    F --> H["SQL Modeling & KPI Marts\n(sql/01..03*.sql)"]
    H --> I["Dashboard\n(Revenue, AOV, Top Products,\nNew vs Returning, Repeat Rate)"]
```

---

## Key Features

- **Synthetic Store Seeding (`src/seed_store.py`)**: Populates 30 INR products across 5 categories, 60 `@example.com` customers, and 150 backdated orders with realistic repeat-buyer behavior, rate-limit handling (`HTTP 429`), and resumable execution.
- **Daily Incremental Simulator (`src/add_daily_orders.py`)**: Adds 4 new orders and updates 1 existing order note each day so BigQuery logs **new**, **updated**, and **skipped** rows.
- **Shopify Dev Dashboard Auth (`src/shopify_auth.py`)**: Uses the modern **Client Credentials Grant** (`POST /admin/oauth/access_token`) to generate 24-hour Admin API access tokens programmatically from `CLIENT_ID` and `CLIENT_SECRET`.
- **Non-API Daily Download (`src/extract_non_api.py`)**: Uses headless **Playwright (Chromium)** to unlock the dev store password page, paginate through `/collections/all`, scrape all 30 storefront products & prices, and capture a screenshot proof (`storefront_proof.png`).
- **Sandbox-Safe BigQuery Upsert (`src/load_bigquery.py`)**: Because free BigQuery Sandbox blocks SQL `MERGE`/`UPDATE`/`DELETE`, this loader computes an MD5 `row_hash` per row, compares against the existing BigQuery table to classify each row as **New**, **Updated**, or **Skipped**, and writes the deduplicated result via a free `WRITE_TRUNCATE` load job.
- **Automated Data Quality Checks (`src/data_quality.py`)**: Queries BigQuery directly to verify `duplicate_pks = 0`, `blank_pks = 0`, and `bq_total_rows >= csv_rows`.
- **Cross-Source Reconciliation**: `v_storefront_vs_api_check` compares Admin API prices against Playwright scraped prices (**30/30 exact matches** across all 4 days).
- **One-Command Daily Runner (`src/run_daily.py`)**: Runs API extract → Playwright scrape → BigQuery load → DQ checks and saves a full log in `evidence/YYYY-MM-DD/pipeline_run.log`.

---

## Latest Metrics (Day 4 — 2026-12-29)

| Metric | Value |
|---|---|
| Paid Orders | 120 *(of 166 total; 24 pending & 22 refunded excluded)* |
| Total Paid Revenue | ₹2,71,893.00 |
| Average Order Value (AOV) | ₹2,265.77 |
| Buying Customers | 45 |
| Repeat Customers (2+ paid orders) | 25 |
| Repeat-Purchase Rate | **55.56%** |
| API vs Playwright Price Match | **30 / 30 (100%)** |

---

## Multi-Day Run Evidence

Full run history is tracked in [`evidence/run_summary.csv`](evidence/run_summary.csv) with per-day raw CSVs, screenshots, logs, and DQ reports under `evidence/YYYY-MM-DD/`.

| Run Date | Orders CSV | New | Updated | Skipped | BQ Total | Dupes | Status |
|---|---|---|---|---|---|---|---|
| `2026-12-26` *(Day 1)* | 150 | 150 | 0 | 0 | 150 | 0 | PASS |
| `2026-12-27` *(Day 2)* | 154 | 4 | 1 | 149 | 154 | 0 | PASS |
| `2026-12-28` *(Day 3)* | 158 | 4 | 1 | 153 | 158 | 0 | PASS |
| `2026-12-29` *(Day 4, run 1)* | 162 | 4 | 1 | 157 | 162 | 0 | PASS |
| `2026-12-29` *(Day 4, run 2)* | 166 | 4 | 1 | 161 | 166 | 0 | PASS |

---

## Dashboard

- **Live Looker Studio Dashboard:** https://datastudio.google.com/reporting/b549c234-8eb5-414b-8ba3-768c04e689e1
- **3 Pages:**
  1. **Executive Overview** — Total Revenue, Paid Orders, AOV, Repeat-Purchase Rate, 44-day Revenue & AOV Trends, Top 10 Products, New vs Returning Customers (Revenue default with optional `total_orders` toggle)
  2. **Products & Categories** — Interactive category filter, Revenue by Category & Brand/Vendor, Volume vs Revenue bubble chart (sized by `avg_unit_price`, colored by `category`), Full 30-product table
  3. **Customers & Data Quality Monitor** — Customer segments, Revenue by Indian City, Order payment status (`paid` / `pending` / `refunded`), Live API vs Playwright Price Reconciliation (**30/30 MATCH**), Top Customers Leaderboard

---

## Project Structure

```text
01_Bedrock_Shopify_Data_Pipeline/
├── src/
│   ├── config.py                  # Loads .env settings and folder paths
│   ├── shopify_auth.py            # Client Credentials token generator
│   ├── shopify_client.py          # REST helper with pagination & 429 retries
│   ├── test_shopify_connection.py # Quick connection & scope test
│   ├── seed_store.py              # Initial 30 products / 60 customers / 150 orders
│   ├── add_daily_orders.py        # Daily +4 new orders & +1 updated order
│   ├── extract_api.py             # Pulls orders, line_items, customers, products
│   ├── extract_non_api.py         # Playwright storefront scrape + screenshot
│   ├── load_bigquery.py           # Sandbox-safe upsert + New/Updated/Skipped log
│   ├── data_quality.py            # BigQuery duplicate & row-count checks
│   ├── run_sql_models.py          # Executes SQL view scripts in BigQuery
│   └── run_daily.py               # One-command daily orchestrator
├── sql/
│   ├── 01_clean_views.sql         # Typed/cleaned views + API vs scrape check
│   ├── 02_star_schema.sql         # dim_customers, dim_products, fct_orders, fct_order_items
│   ├── 03_kpi_marts.sql           # Daily KPIs, Top Products, New vs Returning, Exec Summary
│   └── 04_optional_merge_pattern.sql # Reference SQL MERGE for billing-enabled BigQuery
├── evidence/
│   ├── YYYY-MM-DD/                # Dated CSVs, screenshot proof, run log, DQ report
│   └── run_summary.csv            # Consolidated multi-day audit log
├── dashboard/                     # Dashboard export / screenshots / PBIP files
├── docs/
│   └── Project_Summary_Shubham_Patil.md # Approach, blockers, AI usage, hours spent
├── .env.example                   # Safe template (no secrets)
├── .gitignore                     # Blocks .env, credentials/, .venv/, .playwright-browsers/
└── requirements.txt
```

---

## How to Run Locally

1. Create a virtual environment and install dependencies:
   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   pip install -r requirements.txt
   playwright install chromium
   ```
2. Copy `.env.example` to `.env` and fill in your Shopify Dev Dashboard app credentials, storefront password, and GCP Project ID.
3. Place your BigQuery service-account JSON key at `credentials/bigquery-key.json` (gitignored).
4. Seed the store (once):
   ```powershell
   python -m src.seed_store 150
   ```
5. Run the daily pipeline:
   ```powershell
   python -m src.add_daily_orders   # Skip on Day 1
   python -m src.run_daily
   ```
6. Build/refresh SQL views:
   ```powershell
   python -m src.run_sql_models
   ```

---

## Security & Secrets Hygiene

- `.env` and `credentials/bigquery-key.json` are excluded via `.gitignore`.
- Customer emails use the reserved synthetic domain `@example.com`.
- Phone numbers are intentionally omitted from synthetic customer records.
