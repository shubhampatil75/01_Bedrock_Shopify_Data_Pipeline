-- =====================================================================
-- 01_clean_views.sql
-- Purpose: Clean raw Shopify tables and cast dates/numbers safely.
-- How to run: Paste into BigQuery Studio and click "Run".
-- =====================================================================

-- 1. Clean Products
CREATE OR REPLACE VIEW `bedrock-shopify-pipeline.shopify_data.v_products_clean` AS
SELECT
  CAST(product_id AS STRING) AS product_id,
  title AS product_title,
  product_type AS category,
  vendor,
  status,
  sku,
  SAFE_CAST(price AS FLOAT64) AS unit_price,
  SAFE.TIMESTAMP(created_at) AS created_at,
  SAFE.TIMESTAMP(updated_at) AS updated_at,
  extracted_date
FROM `bedrock-shopify-pipeline.shopify_data.products`;


-- 2. Clean Customers
CREATE OR REPLACE VIEW `bedrock-shopify-pipeline.shopify_data.v_customers_clean` AS
SELECT
  CAST(customer_id AS STRING) AS customer_id,
  CONCAT(COALESCE(first_name, ''), ' ', COALESCE(last_name, '')) AS full_name,
  LOWER(email) AS email,
  city,
  province AS state,
  country,
  SAFE_CAST(orders_count AS INT64) AS shopify_orders_count,
  SAFE_CAST(total_spent AS FLOAT64) AS shopify_total_spent,
  SAFE.TIMESTAMP(created_at) AS created_at,
  SAFE.TIMESTAMP(updated_at) AS updated_at,
  extracted_date
FROM `bedrock-shopify-pipeline.shopify_data.customers`;


-- 3. Clean Orders (with IST order_date matching Asia/Kolkata store timezone)
-- Note: Shopify REST API keeps `processed_at` for backdated/imported orders
-- while setting `created_at` to the API call timestamp, so we prefer `processed_at`.
CREATE OR REPLACE VIEW `bedrock-shopify-pipeline.shopify_data.v_orders_clean` AS
SELECT
  CAST(order_id AS STRING) AS order_id,
  order_name,
  CAST(customer_id AS STRING) AS customer_id,
  COALESCE(SAFE.TIMESTAMP(processed_at), SAFE.TIMESTAMP(created_at)) AS order_timestamp,
  DATE(COALESCE(SAFE.TIMESTAMP(processed_at), SAFE.TIMESTAMP(created_at)), 'Asia/Kolkata') AS order_date,
  SAFE.TIMESTAMP(created_at) AS api_created_at,
  SAFE.TIMESTAMP(processed_at) AS processed_at,
  currency,
  SAFE_CAST(subtotal_price AS FLOAT64) AS subtotal_price,
  SAFE_CAST(total_discounts AS FLOAT64) AS total_discounts,
  SAFE_CAST(total_tax AS FLOAT64) AS total_tax,
  SAFE_CAST(total_price AS FLOAT64) AS total_price,
  LOWER(financial_status) AS financial_status,
  LOWER(fulfillment_status) AS fulfillment_status,
  note,
  -- Treat only 'paid' orders as completed revenue (exclude pending & refunded)
  CASE WHEN LOWER(financial_status) = 'paid' THEN TRUE ELSE FALSE END AS is_paid_order,
  SAFE.TIMESTAMP(updated_at) AS updated_at,
  extracted_date
FROM `bedrock-shopify-pipeline.shopify_data.orders`;


-- 4. Clean Line Items
CREATE OR REPLACE VIEW `bedrock-shopify-pipeline.shopify_data.v_line_items_clean` AS
SELECT
  CAST(line_item_id AS STRING) AS line_item_id,
  CAST(order_id AS STRING) AS order_id,
  CAST(product_id AS STRING) AS product_id,
  CAST(variant_id AS STRING) AS variant_id,
  title AS product_title,
  sku,
  vendor,
  SAFE_CAST(quantity AS INT64) AS quantity,
  SAFE_CAST(price AS FLOAT64) AS unit_price,
  SAFE_CAST(total_discount AS FLOAT64) AS total_discount,
  ROUND((SAFE_CAST(quantity AS INT64) * SAFE_CAST(price AS FLOAT64)) - SAFE_CAST(total_discount AS FLOAT64), 2) AS line_revenue,
  extracted_date
FROM `bedrock-shopify-pipeline.shopify_data.line_items`;


-- 5. Bonus Reconciliation: Compare API prices vs Playwright scraped prices
CREATE OR REPLACE VIEW `bedrock-shopify-pipeline.shopify_data.v_storefront_vs_api_check` AS
SELECT
  p.product_id,
  p.product_title,
  p.unit_price AS api_price,
  SAFE_CAST(s.price_numeric AS FLOAT64) AS scraped_price,
  ROUND(p.unit_price - SAFE_CAST(s.price_numeric AS FLOAT64), 2) AS price_diff,
  CASE
    WHEN s.title IS NULL THEN 'MISSING_ON_STOREFRONT'
    WHEN ABS(p.unit_price - SAFE_CAST(s.price_numeric AS FLOAT64)) < 0.01 THEN 'MATCH'
    ELSE 'PRICE_MISMATCH'
  END AS match_status
FROM `bedrock-shopify-pipeline.shopify_data.v_products_clean` AS p
LEFT JOIN `bedrock-shopify-pipeline.shopify_data.storefront_products` AS s
  ON LOWER(TRIM(p.product_title)) = LOWER(TRIM(s.title));
