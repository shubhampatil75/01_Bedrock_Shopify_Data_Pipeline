"""
Step 6: Run the SQL modeling files against BigQuery to create clean views
and reporting marts (revenue, AOV, top products, new vs returning, repeat rate).

How to run:
    python -m src.run_sql_models
"""

from src.config import SQL_DIR
from src.load_bigquery import get_bigquery_client

SQL_FILES = [
    "01_clean_views.sql",
    "02_star_schema.sql",
    "03_kpi_marts.sql",
]


def main():
    client = get_bigquery_client()
    print("\n=== Running BigQuery SQL Models ===")

    for filename in SQL_FILES:
        sql_path = SQL_DIR / filename
        sql_text = sql_path.read_text(encoding="utf-8")
        print(f"  Running {filename} ...")
        job = client.query(sql_text)
        job.result()  # Wait until views are created
        print(f"  [OK] {filename}")

    # Quick preview of the Executive Summary + API vs Playwright reconciliation
    print("\n=== Executive KPI Preview ===")
    summary_df = client.query(
        "SELECT * FROM `bedrock-shopify-pipeline.shopify_data.mart_executive_summary`"
    ).to_dataframe()
    print(summary_df.to_string(index=False))

    print("\n=== API vs Playwright Price Check ===")
    recon_df = client.query(
        """
        SELECT match_status, COUNT(*) AS product_count
        FROM `bedrock-shopify-pipeline.shopify_data.v_storefront_vs_api_check`
        GROUP BY match_status
        """
    ).to_dataframe()
    print(recon_df.to_string(index=False))


if __name__ == "__main__":
    main()
