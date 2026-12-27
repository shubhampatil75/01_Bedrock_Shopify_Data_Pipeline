-- =====================================================================
-- 04_optional_merge_pattern.sql
-- Reference ONLY (for billing-enabled BigQuery projects!)
--
-- Why we do NOT run this on the free BigQuery Sandbox:
--   BigQuery Sandbox blocks DML statements (MERGE, UPDATE, DELETE) and
--   returns a `billingNotEnabled` error.
--   Therefore, our live pipeline (`src/load_bigquery.py`) performs the
--   same idempotent upsert logic in Python using MD5 `row_hash` +
--   free `WRITE_TRUNCATE` load jobs!
--
-- In a paid/production GCP project, you would load daily data into a
-- staging table (`orders_staging`) and run a MERGE like below:
-- =====================================================================

/*
MERGE `bedrock-shopify-pipeline.shopify_data.orders` AS target
USING `bedrock-shopify-pipeline.shopify_data.orders_staging` AS source
ON target.order_id = source.order_id

WHEN MATCHED AND target.row_hash != source.row_hash THEN
  UPDATE SET
    order_name         = source.order_name,
    customer_id        = source.customer_id,
    updated_at         = source.updated_at,
    total_price        = source.total_price,
    financial_status   = source.financial_status,
    fulfillment_status = source.fulfillment_status,
    note               = source.note,
    row_hash           = source.row_hash,
    loaded_at_utc      = source.loaded_at_utc

WHEN NOT MATCHED THEN
  INSERT ROW;
*/
