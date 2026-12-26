-- Unity Catalog Metric View (YAML 1.1) — Migrada de bi/orders_executive (Power BI TMDL/DAX)
-- Deploy governado via DABs SQL Job: resources/orders_metrics_deploy.job.yml
-- Padrão Databricks: medidas atômicas + razões compostas via MEASURE() + câmbio histórico (BCB PTAX USD + Frankfurter/BCE MXN -> BRL).

CREATE OR REPLACE VIEW IDENTIFIER(:catalog || '.' || :schema || '.orders_executive_metrics')
WITH METRICS
LANGUAGE YAML
AS $$
  version: 1.1
  source: hml_analytics.orders_medallion_hml.gold_orders_daily
  joins:
    - name: dim_fx_ptax
      source: hml_analytics.reference_fx.bcb_ptax_daily_rates
      'on': source.currency_code = dim_fx_ptax.currency_code AND source.fx_rate_date = dim_fx_ptax.rate_date
  comment: "Camada semântica governada migrada do Power BI OrdersExecutive para Databricks Unity Catalog. Política FX (Item 10 / A1 / A2): medidas sem sufixo preservam moeda nativa por Country Code (BR=BRL, US=USD, MX=MXN); consolidação multi-país em moeda base BRL (Real) pela taxa histórica da data do pedido (ou última cotação anterior) via hml_analytics.reference_fx.bcb_ptax_daily_rates — fontes BCB PTAX (USD) e Frankfurter/BCE (MXN)."
  dimensions:
    - name: Order Date
      expr: source.order_date
      comment: "Data de referência do pedido (chave de calendário)"
    - name: Order Year
      expr: "YEAR(source.order_date)"
      comment: "Ano fiscal do pedido"
    - name: Country Code
      expr: source.country_code
      comment: "Código ISO-2 do país (BR, US, MX)"
    - name: Currency Code
      expr: source.currency_code
      comment: "Código ISO-3 da moeda nativa do país (BRL, USD, MXN)"
    - name: FX Rate Date
      expr: source.fx_rate_date
      comment: "Data da cotação histórica aplicada ao pedido (data do pedido ou última cotação anterior)"
  measures:
    - name: Gross Revenue
      expr: "COALESCE(SUM(source.gross_revenue), 0)"
      comment: "Receita bruta total em moeda nativa (migrada de DAX: COALESCE(SUM(gold_orders_daily[gross_revenue]), 0))"
    - name: Net Revenue
      expr: "COALESCE(SUM(source.net_revenue), 0)"
      comment: "Receita líquida total em moeda nativa (migrada de DAX: COALESCE(SUM(gold_orders_daily[net_revenue]), 0))"
    - name: Completed Orders
      expr: "COALESCE(SUM(source.completed_orders), 0)"
      comment: "Volume de pedidos concluídos (migrada de DAX: COALESCE(SUM(gold_orders_daily[completed_orders]), 0))"
    - name: Average Ticket
      expr: "COALESCE(TRY_DIVIDE(MEASURE(`Net Revenue`), MEASURE(`Completed Orders`)), 0)"
      comment: "Ticket médio composável em moeda nativa (migrada de DAX: DIVIDE([Net Revenue], [Completed Orders], 0))"
    - name: Net Margin %
      expr: "COALESCE(TRY_DIVIDE(MEASURE(`Net Revenue`), MEASURE(`Gross Revenue`)), 0)"
      comment: "Margem líquida percentual composável (migrada de DAX: DIVIDE([Net Revenue], [Gross Revenue], 0))"
    - name: Net Revenue YTD
      expr: "COALESCE(SUM(source.net_revenue), 0)"
      window:
        - order: Order Date
          range: cumulative
          semiadditive: last
      comment: "Receita líquida acumulada no ano em moeda nativa (migrada de DAX: TOTALYTD([Net Revenue], dim_calendar[order_date]))"
    - name: Discount Amount
      expr: "MEASURE(`Gross Revenue`) - MEASURE(`Net Revenue`)"
      comment: "Métrica gerada automaticamente a partir de DAX (bi/orders_executive_rebuilt): [Gross Revenue] - [Net Revenue]"
    - name: Discount Rate %
      expr: "COALESCE(TRY_DIVIDE(MEASURE(`Discount Amount`), MEASURE(`Gross Revenue`)), 0)"
      comment: "Métrica gerada automaticamente a partir de DAX (bi/orders_executive_rebuilt): DIVIDE([Discount Amount], [Gross Revenue], 0)"
    - name: Gross Ticket
      expr: "COALESCE(TRY_DIVIDE(MEASURE(`Gross Revenue`), MEASURE(`Completed Orders`)), 0)"
      comment: "Métrica gerada automaticamente a partir de DAX (bi/orders_executive_rebuilt): DIVIDE([Gross Revenue], [Completed Orders], 0)"
    - name: Gross Revenue (BRL)
      expr: "CASE WHEN COUNT(*) = 0 THEN 0 WHEN COUNT(dim_fx_ptax.rate_to_brl) < COUNT(*) THEN NULL ELSE SUM(source.gross_revenue * dim_fx_ptax.rate_to_brl) END"
      comment: "Receita bruta consolidada em BRL (Real) pela taxa histórica da data do pedido — BCB PTAX (USD) + Frankfurter/BCE (MXN); retorna NULL se faltar taxa FX para qualquer linha"
    - name: Net Revenue (BRL)
      expr: "CASE WHEN COUNT(*) = 0 THEN 0 WHEN COUNT(dim_fx_ptax.rate_to_brl) < COUNT(*) THEN NULL ELSE SUM(source.net_revenue * dim_fx_ptax.rate_to_brl) END"
      comment: "Receita líquida consolidada em BRL (Real) pela taxa histórica da data do pedido — BCB PTAX (USD) + Frankfurter/BCE (MXN); retorna NULL se faltar taxa FX para qualquer linha"
    - name: Discount Amount (BRL)
      expr: "MEASURE(`Gross Revenue (BRL)`) - MEASURE(`Net Revenue (BRL)`)"
      comment: "Desconto total consolidado em BRL (Real) — BCB PTAX (USD) + Frankfurter/BCE (MXN)"
    - name: Average Ticket (BRL)
      expr: "TRY_DIVIDE(MEASURE(`Net Revenue (BRL)`), MEASURE(`Completed Orders`))"
      comment: "Ticket médio consolidado em BRL (Real) — BCB PTAX (USD) + Frankfurter/BCE (MXN); preserva NULL quando faltar taxa FX"
$$;
