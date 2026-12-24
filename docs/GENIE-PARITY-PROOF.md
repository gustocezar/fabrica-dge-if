# Prova Autônoma da 5ª Ponta — Databricks Genie ↔ UC Metric View ↔ Power BI

- **Status:** `✅ 5-WAY PARITY PASS`
- **Validado em:** `2026-12-24T11:56:39.404949+00:00`
- **Genie Space ID:** `01f1fedb17aa127bbec913882df6b7d7` ([Abrir no Databricks](https://dbc-15c48c79-7aa2.cloud.databricks.com/genie/rooms/01f1fedb17aa127bbec913882df6b7d7))
- **Conversation ID:** `01f1ff91069d13d9881c03db62b9f5d4` · **Statement ID:** `01f1ff91-097f-18f9-a5d6-fd7aae3ddfcf`
- **Total de comparações 5 Pontas:** `112` (`103` 4-way + `9` Genie ao vivo) · **Diferença máxima Genie:** `0.003878%`

## Pergunta em Português enviada à Genie
> Qual foi a receita líquida, desconto total e margem líquida por país?

## SQL Gerado pela Genie (Governança `MEASURE()` = `True`)
```sql
SELECT `Country Code`, MEASURE(`Net Revenue`) AS net_revenue, MEASURE(`Discount Amount`) AS discount_amount, ROUND(MEASURE(`Net Margin %`) * 100, 2) AS net_margin_pct FROM main.orders_medallion_dev.orders_executive_metrics GROUP BY ALL ORDER BY net_revenue DESC
```

## Tabela de Paridade (Origem Power BI / UC Metric View vs. Resposta Real da Genie)

| País | Métrica | Valor UC / Power BI | Valor Retornado pela Genie | Diferença % | Status |
| :--- | :--- | :---: | :---: | :---: | :---: |
| `BR` | `discount_amount` | `1295.0` | `1295.0` | `0.0%` | ✅ PASS |
| `BR` | `net_margin_pct` | `90.0` | `90.0` | `0.0%` | ✅ PASS |
| `BR` | `net_revenue` | `11655.0` | `11655.0` | `0.0%` | ✅ PASS |
| `MX` | `discount_amount` | `400.0` | `400.0` | `0.0%` | ✅ PASS |
| `MX` | `net_margin_pct` | `90.0` | `90.0` | `0.0%` | ✅ PASS |
| `MX` | `net_revenue` | `3600.0` | `3600.0` | `0.0%` | ✅ PASS |
| `US` | `discount_amount` | `665.0` | `665.0` | `0.0%` | ✅ PASS |
| `US` | `net_margin_pct` | `90.2635` | `90.26` | `0.003878%` | ✅ PASS |
| `US` | `net_revenue` | `6165.0` | `6165.0` | `0.0%` | ✅ PASS |
