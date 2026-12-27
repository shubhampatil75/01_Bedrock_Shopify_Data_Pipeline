"""
Data quality check script (verifies BigQuery directly after each load):
  - Checks total rows vs unique primary keys (duplicates MUST be 0!)
  - Checks null/blank primary keys (MUST be 0!)
  - Compares BigQuery row count >= today's CSV row count
  - Saves evidence/YYYY-MM-DD/dq_checks.csv

How to run:
    python -m src.data_quality
"""

import sys
from datetime import datetime
import pandas as pd

from src.config import BQ_DATASET, EVIDENCE_DIR, GCP_PROJECT_ID
from src.load_bigquery import TABLES, get_bigquery_client


def run_checks(run_date=None):
    """Run row-count and duplicate checks against BigQuery tables."""
    if run_date is None:
        run_date = datetime.now().strftime("%Y-%m-%d")

    date_dir = EVIDENCE_DIR / run_date
    client = get_bigquery_client()

    print(f"\n=== Data Quality Checks ({run_date}) ===")
    results = []
    all_passed = True

    for table_name, rel_csv, pk_col in TABLES:
        csv_path = date_dir / rel_csv
        csv_rows = len(pd.read_csv(csv_path)) if csv_path.exists() else 0

        table_id = f"{GCP_PROJECT_ID}.{BQ_DATASET}.{table_name}"
        query = f"""
            SELECT
                COUNT(*) AS total_rows,
                COUNT(DISTINCT {pk_col}) AS unique_pks,
                COUNTIF({pk_col} IS NULL OR CAST({pk_col} AS STRING) = '') AS blank_pks
            FROM `{table_id}`
        """
        df = client.query(query).to_dataframe()
        total_rows = int(df["total_rows"].iloc[0])
        unique_pks = int(df["unique_pks"].iloc[0])
        blank_pks = int(df["blank_pks"].iloc[0])
        duplicates = total_rows - unique_pks

        passed = (duplicates == 0) and (blank_pks == 0) and (total_rows >= csv_rows)
        status = "PASS" if passed else "FAIL"
        if not passed:
            all_passed = False

        print(
            f"  [{status}] {table_name:<20} | BQ Rows: {total_rows:>4} | CSV Rows: {csv_rows:>4} | "
            f"Dupes: {duplicates} | Blank PKs: {blank_pks}"
        )

        results.append({
            "run_date": run_date,
            "table_name": table_name,
            "csv_rows": csv_rows,
            "bq_total_rows": total_rows,
            "unique_pks": unique_pks,
            "duplicate_pks": duplicates,
            "blank_pks": blank_pks,
            "status": status,
        })

    out_path = date_dir / "dq_checks.csv"
    pd.DataFrame(results).to_csv(out_path, index=False)
    print(f"  [OK] DQ report saved -> {out_path}")

    if all_passed:
        print("  ALL DATA QUALITY CHECKS PASSED!")
    else:
        print("  WARNING: One or more checks FAILED — inspect dq_checks.csv!")

    return all_passed


if __name__ == "__main__":
    chosen_date = sys.argv[1] if len(sys.argv) > 1 else None
    run_checks(chosen_date)
