"""
ONE-COMMAND daily pipeline runner!

Runs all 4 steps in order and saves a full log file in evidence/YYYY-MM-DD/pipeline_run.log:
  1. Shopify Admin API extract (orders, line_items, customers, products)
  2. Playwright non-API storefront scrape (products + screenshot proof)
  3. BigQuery Sandbox load (new / updated / skipped tracking, zero duplicates)
  4. Data quality checks (row counts & duplicate check directly on BigQuery)

How to run each day:
    python -m src.run_daily
"""

import sys
from datetime import datetime

from src.config import EVIDENCE_DIR
from src.data_quality import run_checks
from src.extract_api import run_extract
from src.extract_non_api import run_non_api_extract
from src.load_bigquery import load_all_tables


class TeeOutput:
    """Writes print output to BOTH the terminal AND a log file."""

    def __init__(self, log_file):
        self.terminal = sys.stdout
        self.log_file = log_file

    def write(self, message):
        self.terminal.write(message)
        self.log_file.write(message)

    def flush(self):
        self.terminal.flush()
        self.log_file.flush()


def main():
    run_date = sys.argv[1] if len(sys.argv) > 1 else datetime.now().strftime("%Y-%m-%d")
    date_dir = EVIDENCE_DIR / run_date
    date_dir.mkdir(parents=True, exist_ok=True)
    log_path = date_dir / "pipeline_run.log"

    started = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    original_stdout = sys.stdout

    with open(log_path, "a", encoding="utf-8") as log_file:
        sys.stdout = TeeOutput(log_file)
        try:
            print("=" * 65)
            print(f"DAILY PIPELINE RUN | Date: {run_date} | Started: {started}")
            print("=" * 65)

            run_extract(run_date)
            run_non_api_extract(run_date)
            load_all_tables(run_date)
            passed = run_checks(run_date)

            finished = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            print("\n" + "=" * 65)
            print(f"RUN FINISHED | Status: {'PASS' if passed else 'CHECK FAILURES'} | Ended: {finished}")
            print(f"Log saved -> {log_path}")
            print("=" * 65 + "\n")
        finally:
            sys.stdout = original_stdout


if __name__ == "__main__":
    main()
