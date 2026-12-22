-- Grain: daily cost & DBU by workspace, SKU, and custom tag (cost_center / project)
-- Source: Databricks Unity Catalog System Tables (`system.billing.usage`, `system.billing.list_prices`)
-- Use in Databricks AI/BI Dashboards or SQL Alerts for FinOps monitoring.

SELECT
  u.usage_date,
  u.sku_name,
  COALESCE(u.custom_tags['cost_center'], 'UNALLOCATED') AS cost_center,
  COALESCE(u.custom_tags['project'], 'UNALLOCATED') AS project,
  COALESCE(u.custom_tags['environment'], 'unknown') AS environment,
  ROUND(SUM(u.usage_quantity), 4) AS total_dbus,
  ROUND(SUM(u.usage_quantity * CAST(p.pricing.default AS DOUBLE)), 2) AS estimated_list_usd
FROM system.billing.usage AS u
LEFT JOIN system.billing.list_prices AS p
  ON u.sku_name = p.sku_name
  AND u.usage_end_time >= p.price_start_time
  AND (p.price_end_time IS NULL OR u.usage_end_time < p.price_end_time)
WHERE u.usage_date >= DATE_SUB(CURRENT_DATE(), 30)
GROUP BY
  u.usage_date,
  u.sku_name,
  COALESCE(u.custom_tags['cost_center'], 'UNALLOCATED'),
  COALESCE(u.custom_tags['project'], 'UNALLOCATED'),
  COALESCE(u.custom_tags['environment'], 'unknown')
ORDER BY u.usage_date DESC, estimated_list_usd DESC;
