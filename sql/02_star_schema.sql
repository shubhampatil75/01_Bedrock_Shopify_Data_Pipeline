-- =====================================================================
-- 02_star_schema.sql
-- Purpose: Build clean analytics tables (dimensions + facts) for dashboards.
-- Prerequisite: Run 01_clean_views.sql first.
-- =====================================================================

-- Dimension: Products
CREATE OR REPLACE VIEW `bedrock-shopify-pipeline.shopify_data.dim_products` AS
SELECT
  product_id,
  product_title,
  category,
  vendor,
  sku,
  unit_price,
  status
FROM `bedrock-shopify-pipeline.shopify_data.v_products_clean`;


-- Dimension: Customers (with repeat-buyer flag from paid orders)
CREATE OR REPLACE VIEW `bedrock-shopify-pipeline.shopify_data.dim_customers` AS
WITH customer_orders AS (
  SELECT
    customer_id,
    COUNT(*) AS paid_orders,
    ROUND(SUM(total_price), 2) AS lifetime_revenue,
    MIN(order_date) AS first_order_date,
    MAX(order_date) AS last_order_date
  FROM `bedrock-shopify-pipeline.shopify_data.v_orders_clean`
  WHERE is_paid_order = TRUE
  GROUP BY customer_id
)
SELECT
  c.customer_id,
  c.full_name,
  c.email,
  c.city,
  c.state,
  c.country,
  COALESCE(co.paid_orders, 0) AS paid_orders,
  COALESCE(co.lifetime_revenue, 0.0) AS lifetime_revenue,
  co.first_order_date,
  co.last_order_date,
  CASE
    WHEN COALESCE(co.paid_orders, 0) >= 2 THEN 'Repeat Customer'
    WHEN COALESCE(co.paid_orders, 0) = 1 THEN 'One-Time Customer'
    ELSE 'No Paid Orders'
  END AS customer_segment
FROM `bedrock-shopify-pipeline.shopify_data.v_customers_clean` AS c
LEFT JOIN customer_orders AS co
  ON c.customer_id = co.customer_id;


-- Fact: Orders (labels EVERY paid order as 'New' or 'Returning')
CREATE OR REPLACE VIEW `bedrock-shopify-pipeline.shopify_data.fct_orders` AS
WITH ranked_orders AS (
  SELECT
    *,
    CASE
      WHEN is_paid_order = TRUE THEN
        ROW_NUMBER() OVER (
          PARTITION BY customer_id, is_paid_order
          ORDER BY order_timestamp ASC, order_id ASC
        )
      ELSE NULL
    END AS customer_paid_order_number
  FROM `bedrock-shopify-pipeline.shopify_data.v_orders_clean`
)
SELECT
  order_id,
  order_name,
  customer_id,
  order_timestamp,
  order_date,
  DATE_TRUNC(order_date, WEEK(MONDAY)) AS order_week,
  DATE_TRUNC(order_date, MONTH) AS order_month,
  currency,
  subtotal_price,
  total_discounts,
  total_tax,
  total_price,
  financial_status,
  fulfillment_status,
  is_paid_order,
  customer_paid_order_number,
  CASE
    WHEN customer_paid_order_number = 1 THEN 'New'
    WHEN customer_paid_order_number > 1 THEN 'Returning'
    ELSE 'Unpaid/Refunded'
  END AS customer_type
FROM ranked_orders;


-- Fact: Order Items (joins line items with order date & product category)
CREATE OR REPLACE VIEW `bedrock-shopify-pipeline.shopify_data.fct_order_items` AS
SELECT
  li.line_item_id,
  li.order_id,
  o.order_date,
  o.order_month,
  o.customer_id,
  o.customer_type,
  o.financial_status,
  o.is_paid_order,
  li.product_id,
  COALESCE(p.product_title, li.product_title) AS product_title,
  COALESCE(p.category, 'Unknown') AS category,
  COALESCE(p.vendor, li.vendor) AS vendor,
  li.sku,
  li.quantity,
  li.unit_price,
  li.total_discount,
  li.line_revenue
FROM `bedrock-shopify-pipeline.shopify_data.v_line_items_clean` AS li
INNER JOIN `bedrock-shopify-pipeline.shopify_data.fct_orders` AS o
  ON li.order_id = o.order_id
LEFT JOIN `bedrock-shopify-pipeline.shopify_data.dim_products` AS p
  ON li.product_id = p.product_id;
