"""
Step 5: Load daily CSV files into Google BigQuery Sandbox WITHOUT duplicates.

Why Python compares rows instead of SQL MERGE:
  Google's free BigQuery Sandbox does NOT allow SQL MERGE / UPDATE / DELETE.
  So we:
    1. Read today's CSV file
    2. Compute a simple MD5 fingerprint (row_hash) for each row
    3. Compare each row against what is already in BigQuery:
         - ID not found           -> NEW row
         - ID found, hash changed -> UPDATED row
         - ID found, same hash    -> SKIPPED row (no change!)
    4. Write the clean, deduplicated table back using WRITE_TRUNCATE
       (load jobs are 100% free in BigQuery Sandbox!)
    5. Log counts (new, updated, skipped, duplicates) into evidence/run_summary.csv

How to run:
    python -m src.load_bigquery
    python -m src.load_bigquery 2026-12-25
"""

import hashlib
import os
import sys
from datetime import datetime
import pandas as pd
from google.cloud import bigquery

from src.config import (
    BQ_DATASET,
    EVIDENCE_DIR,
    GCP_PROJECT_ID,
    GOOGLE_APPLICATION_CREDENTIALS,
    PROJECT_ROOT,
)

# Tables to load: (BigQuery table name, CSV path inside evidence/DATE/, primary key column)
TABLES = [
    ("products", "api/products.csv", "product_id"),
    ("customers", "api/customers.csv", "customer_id"),
    ("orders", "api/orders.csv", "order_id"),
    ("line_items", "api/line_items.csv", "line_item_id"),
    ("storefront_products", "non_api/storefront_products.csv", "product_handle"),
]


def get_bigquery_client():
    """Connect to Google BigQuery using your local JSON key file."""
    if not GCP_PROJECT_ID:
        raise ValueError("GCP_PROJECT_ID is empty in .env. Paste your Project ID and save .env!")

    key_path = PROJECT_ROOT / GOOGLE_APPLICATION_CREDENTIALS
    if not key_path.exists():
        raise FileNotFoundError(
            f"BigQuery key file not found at:\n  {key_path}\n"
            "Make sure you renamed it to 'bigquery-key.json' and put it in the 'credentials' folder."
        )

    os.environ["GOOGLE_APPLICATION_CREDENTIALS"] = str(key_path)
    return bigquery.Client(project=GCP_PROJECT_ID)


def clean_dataframe(df, pk_col):
    """Clean ID columns as strings and add a consistent row_hash for change detection."""
    df = df.copy()

    # Keep IDs as clean text strings (avoids '.0' or scientific notation)
    for col in df.columns:
        if col == pk_col or col.endswith("_id"):
            df[col] = df[col].fillna("").astype(str).str.replace(r"\.0$", "", regex=True)

    # Remove any duplicate keys inside the same CSV file (keep last occurrence)
    df = df.drop_duplicates(subset=[pk_col], keep="last").reset_index(drop=True)

    # Build a fingerprint from all columns EXCEPT extracted_date and row_hash
    # (so re-loading the exact same data on a new day counts as SKIPPED, not UPDATED!)
    ignore_cols = {"extracted_date", "row_hash", "loaded_at_utc"}
    hash_cols = [c for c in df.columns if c not in ignore_cols]

    hashes = []
    for _, row in df.iterrows():
        parts = []
        for col in hash_cols:
            value = row[col]
            if pd.isna(value):
                parts.append("")
            else:
                parts.append(str(value).strip())
        combined = "|".join(parts)
        row_hash = hashlib.md5(combined.encode("utf-8")).hexdigest()
        hashes.append(row_hash)

    df["row_hash"] = hashes
    df["loaded_at_utc"] = datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S")
    return df


def read_existing_table(client, table_id):
    """Return existing BigQuery table as a DataFrame, or None if it doesn't exist yet."""
    try:
        client.get_table(table_id)
    except Exception:
        return None

    query = f"SELECT * FROM `{table_id}`"
    return client.query(query).to_dataframe()


def upsert_table(client, table_name, csv_path, pk_col, run_date):
    """Load one CSV into BigQuery with new / updated / skipped row tracking."""
    table_id = f"{GCP_PROJECT_ID}.{BQ_DATASET}.{table_name}"
    incoming_raw = pd.read_csv(csv_path)
    incoming_df = clean_dataframe(incoming_raw, pk_col)

    existing_df = read_existing_table(client, table_id)

    new_count = 0
    updated_count = 0
    skipped_count = 0

    if existing_df is None or len(existing_df) == 0:
        # First-ever load: every row is brand new!
        final_df = incoming_df
        new_count = len(incoming_df)
    else:
        # Keep ID column clean on existing data too
        existing_df = existing_df.copy()
        existing_df[pk_col] = existing_df[pk_col].fillna("").astype(str).str.replace(r"\.0$", "", regex=True)

        # Build a dictionary of existing rows by primary key for easy lookup
        existing_by_key = {}
        for _, row in existing_df.iterrows():
            existing_by_key[row[pk_col]] = row.to_dict()

        # Compare each incoming row against the existing table
        for _, row in incoming_df.iterrows():
            key = row[pk_col]
            if key not in existing_by_key:
                new_count += 1
                existing_by_key[key] = row.to_dict()
            elif existing_by_key[key].get("row_hash") != row["row_hash"]:
                updated_count += 1
                existing_by_key[key] = row.to_dict()
            else:
                skipped_count += 1

        final_df = pd.DataFrame(list(existing_by_key.values()))

    # Convert all text-like object columns cleanly for BigQuery upload
    for col in final_df.columns:
        if final_df[col].dtype == "object":
            final_df[col] = final_df[col].fillna("").astype(str)

    # Write final deduplicated snapshot to BigQuery (free load job in Sandbox!)
    job_config = bigquery.LoadJobConfig(write_disposition="WRITE_TRUNCATE")
    job = client.load_table_from_dataframe(final_df, table_id, job_config=job_config)
    job.result()  # Wait until upload completes

    # Quick duplicate check
    duplicate_count = int(final_df.duplicated(subset=[pk_col]).sum())

    summary = {
        "run_date": run_date,
        "timestamp_utc": datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S"),
        "table_name": table_name,
        "csv_rows": len(incoming_raw),
        "new_rows": new_count,
        "updated_rows": updated_count,
        "skipped_rows": skipped_count,
        "bq_total_rows": len(final_df),
        "duplicate_pks": duplicate_count,
    }

    print(
        f"  [OK] {table_name:<20} | CSV: {len(incoming_raw):>4} | "
        f"New: {new_count:>3} | Updated: {updated_count:>3} | Skipped: {skipped_count:>3} | "
        f"BQ Total: {len(final_df):>4} | Dupes: {duplicate_count}"
    )
    return summary


def append_run_summary(rows):
    """Save today's report and append it to evidence/run_summary.csv."""
    summary_file = EVIDENCE_DIR / "run_summary.csv"
    new_df = pd.DataFrame(rows)

    if summary_file.exists():
        old_df = pd.read_csv(summary_file)
        combined = pd.concat([old_df, new_df], ignore_index=True)
    else:
        combined = new_df

    combined.to_csv(summary_file, index=False)
    print(f"\n  [OK] Updated multi-day log -> {summary_file}")


def load_all_tables(run_date=None):
    """Load all 5 CSV files for the given date folder into BigQuery."""
    if run_date is None:
        run_date = datetime.now().strftime("%Y-%m-%d")

    date_dir = EVIDENCE_DIR / run_date
    print(f"\n=== BigQuery Load ({run_date}) ===")
    print(f"  Project : {GCP_PROJECT_ID}")
    print(f"  Dataset : {BQ_DATASET}")

    client = get_bigquery_client()

    results = []
    for table_name, rel_csv, pk_col in TABLES:
        csv_path = date_dir / rel_csv
        if not csv_path.exists():
            print(f"  [SKIP] File missing: {csv_path}")
            continue
        summary = upsert_table(client, table_name, csv_path, pk_col, run_date)
        results.append(summary)

    # Save today's report + append to multi-day summary CSV
    if results:
        day_report = date_dir / "bq_load_report.csv"
        pd.DataFrame(results).to_csv(day_report, index=False)
        append_run_summary(results)

    return results


if __name__ == "__main__":
    chosen_date = sys.argv[1] if len(sys.argv) > 1 else None
    load_all_tables(chosen_date)
