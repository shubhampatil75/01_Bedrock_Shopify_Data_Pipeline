-- =====================================================================
-- 03_kpi_marts.sql
-- Purpose: Ready-to-chart views covering EVERY metric in the assignment:
--   1. Revenue over time
--   2. Average Order Value (AOV)
--   3. Top products
--   4. New vs returning customers
--   5. Repeat-purchase rate
-- Prerequisite: Run 01_clean_views.sql and 02_star_schema.sql first.
-- =====================================================================

-- 1. Daily KPIs (use for Revenue Over Time & AOV trend charts)
CREATE OR REPLACE VIEW `bedrock-shopify-pipeline.shopify_data.mart_daily_kpis` AS
SELECT
  order_date,
  COUNT(DISTINCT order_id) AS total_orders,
  COUNT(DISTINCT customer_id) AS active_customers,
  ROUND(SUM(total_price), 2) AS total_revenue,
  ROUND(AVG(total_price), 2) AS avg_order_value,
  COUNTIF(customer_type = 'New') AS new_customer_orders,
  COUNTIF(customer_type = 'Returning') AS returning_customer_orders,
  ROUND(SUM(CASE WHEN customer_type = 'New' THEN total_price ELSE 0 END), 2) AS new_customer_revenue,
  ROUND(SUM(CASE WHEN customer_type = 'Returning' THEN total_price ELSE 0 END), 2) AS returning_customer_revenue
FROM `bedrock-shopify-pipeline.shopify_data.fct_orders`
WHERE is_paid_order = TRUE
GROUP BY order_date
ORDER BY order_date;


-- 2. Top Products (use for Top Products bar chart)
CREATE OR REPLACE VIEW `bedrock-shopify-pipeline.shopify_data.mart_top_products` AS
SELECT
  product_id,
  product_title,
  category,
  vendor,
  SUM(quantity) AS units_sold,
  COUNT(DISTINCT order_id) AS order_count,
  ROUND(SUM(line_revenue), 2) AS total_revenue,
  ROUND(AVG(unit_price), 2) AS avg_unit_price
FROM `bedrock-shopify-pipeline.shopify_data.fct_order_items`
WHERE is_paid_order = TRUE
GROUP BY product_id, product_title, category, vendor
ORDER BY total_revenue DESC;


-- 3. New vs Returning Breakdown (use for Donut / Stacked Bar chart)
CREATE OR REPLACE VIEW `bedrock-shopify-pipeline.shopify_data.mart_new_vs_returning` AS
SELECT
  customer_type,
  COUNT(DISTINCT order_id) AS total_orders,
  COUNT(DISTINCT customer_id) AS unique_customers,
  ROUND(SUM(total_price), 2) AS total_revenue,
  ROUND(AVG(total_price), 2) AS avg_order_value
FROM `bedrock-shopify-pipeline.shopify_data.fct_orders`
WHERE is_paid_order = TRUE
GROUP BY customer_type;


-- 4. Overall Executive Summary (single-row KPI card table incl. Repeat-Purchase Rate!)
CREATE OR REPLACE VIEW `bedrock-shopify-pipeline.shopify_data.mart_executive_summary` AS
WITH customer_stats AS (
  SELECT
    COUNTIF(paid_orders >= 1) AS total_buying_customers,
    COUNTIF(paid_orders >= 2) AS repeat_customers
  FROM `bedrock-shopify-pipeline.shopify_data.dim_customers`
),
order_stats AS (
  SELECT
    COUNT(*) AS total_paid_orders,
    ROUND(SUM(total_price), 2) AS total_revenue,
    ROUND(AVG(total_price), 2) AS overall_aov
  FROM `bedrock-shopify-pipeline.shopify_data.fct_orders`
  WHERE is_paid_order = TRUE
)
SELECT
  o.total_paid_orders,
  o.total_revenue,
  o.overall_aov,
  c.total_buying_customers,
  c.repeat_customers,
  ROUND(SAFE_DIVIDE(c.repeat_customers, c.total_buying_customers) * 100, 2) AS repeat_purchase_rate_pct
FROM order_stats AS o
CROSS JOIN customer_stats AS c;
