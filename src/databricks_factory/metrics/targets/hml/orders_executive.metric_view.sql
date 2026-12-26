-- Unity Catalog Metric View (YAML 1.1) — Migrada de bi/orders_executive (Power BI TMDL/DAX)
-- Deploy governado via DABs SQL Job: resources/orders_metrics_deploy.job.yml
-- Padrão Databricks: medidas atômicas + razões compostas via MEASURE() para re-agregação segura.

CREATE OR REPLACE VIEW IDENTIFIER(:catalog || '.' || :schema || '.orders_executive_metrics')
WITH METRICS
LANGUAGE YAML
AS $$
  version: 1.1
  source: hml_analytics.orders_medallion_hml.gold_orders_daily
  comment: "Camada semântica governada migrada do Power BI OrdersExecutive para Databricks Unity Catalog. Política FX (Item 10): receitas em moeda nativa por Country Code (BR=BRL, US=USD, MX=MXN); consolidação multi-país bloqueada até definição da fonte oficial de taxa FX para conversão em moeda base BRL (Real), ex.: main.reference_fx.bcb_ptax_daily_rates (fx_normalization.py)."
  dimensions:
    - name: Order Date
      expr: order_date
      comment: "Data de referência do pedido (chave de calendário)"
    - name: Order Year
      expr: "YEAR(order_date)"
      comment: "Ano fiscal do pedido"
    - name: Country Code
      expr: country_code
      comment: "Código ISO-2 do país (BR, US, MX)"
  measures:
    - name: Gross Revenue
      expr: "COALESCE(SUM(gross_revenue), 0)"
      comment: "Receita bruta total (migrada de DAX: COALESCE(SUM(gold_orders_daily[gross_revenue]), 0))"
    - name: Net Revenue
      expr: "COALESCE(SUM(net_revenue), 0)"
      comment: "Receita líquida total (migrada de DAX: COALESCE(SUM(gold_orders_daily[net_revenue]), 0))"
    - name: Completed Orders
      expr: "COALESCE(SUM(completed_orders), 0)"
      comment: "Volume de pedidos concluídos (migrada de DAX: COALESCE(SUM(gold_orders_daily[completed_orders]), 0))"
    - name: Average Ticket
      expr: "COALESCE(TRY_DIVIDE(MEASURE(`Net Revenue`), MEASURE(`Completed Orders`)), 0)"
      comment: "Ticket médio composável (migrada de DAX: DIVIDE([Net Revenue], [Completed Orders], 0))"
    - name: Net Margin %
      expr: "COALESCE(TRY_DIVIDE(MEASURE(`Net Revenue`), MEASURE(`Gross Revenue`)), 0)"
      comment: "Margem líquida percentual composável (migrada de DAX: DIVIDE([Net Revenue], [Gross Revenue], 0))"
    - name: Net Revenue YTD
      expr: "COALESCE(SUM(net_revenue), 0)"
      window:
        - order: Order Date
          range: cumulative
          semiadditive: last
      comment: "Receita líquida acumulada no ano (migrada de DAX: TOTALYTD([Net Revenue], dim_calendar[order_date]))"
    - name: Discount Amount
      expr: "MEASURE(`Gross Revenue`) - MEASURE(`Net Revenue`)"
      comment: "Métrica gerada automaticamente a partir de DAX (bi/orders_executive_rebuilt): [Gross Revenue] - [Net Revenue]"
    - name: Discount Rate %
      expr: "COALESCE(TRY_DIVIDE(MEASURE(`Discount Amount`), MEASURE(`Gross Revenue`)), 0)"
      comment: "Métrica gerada automaticamente a partir de DAX (bi/orders_executive_rebuilt): DIVIDE([Discount Amount], [Gross Revenue], 0)"
    - name: Gross Ticket
      expr: "COALESCE(TRY_DIVIDE(MEASURE(`Gross Revenue`), MEASURE(`Completed Orders`)), 0)"
      comment: "Métrica gerada automaticamente a partir de DAX (bi/orders_executive_rebuilt): DIVIDE([Gross Revenue], [Completed Orders], 0)"
$$;
