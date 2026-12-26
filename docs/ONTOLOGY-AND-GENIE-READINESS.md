# Camada de Ontologia de Negócio & Prontidão Databricks Genie

**Domínio:** `commercial-orders` · **Versão da Ontologia:** `1.0.0` · **Owner:** `data-engineering`  
**Genie & Ontology Readiness Score:** **`100/100 — A+ (Production Ready)`**  
**Artefatos exportados:** [`ontology/orders_ontology.jsonld`](../ontology/orders_ontology.jsonld) · [`ontology/genie_space_bundle.json`](../ontology/genie_space_bundle.json) · [`ontology/orders_ontology.yaml`](../ontology/orders_ontology.yaml)

---

## 1. Modelo Ontológico de Entidades & Relacionamentos

```mermaid
erDiagram
    Order }o--|| Customer : "REL_ORDER_CUSTOMER"
    ExecutiveOrdersSummary }o--|| Geography : "REL_ORDER_GEOGRAPHY"
    ExecutiveOrdersSummary }o--|| FiscalCalendar : "REL_ORDER_CALENDAR"
```

| Entidade | Objeto Unity Catalog | Chave Primária | Classificação PII / LGPD | Granularidade |
| :--- | :--- | :--- | :--- | :--- |
| **Order** (Pedido Comercial) | `main.orders_medallion_dev.silver_orders_clean` | `order_id` | `pseudonymized-sha256` | 1 linha por order_id único validado |
| **Customer** (Cliente (Pseudonimizado LGPD)) | `main.orders_medallion_dev.silver_orders_clean` | `customer_email_hash` | `restricted-hashed-lgpd` | 1 identidade pseudonimizada por customer_email_hash |
| **Geography** (País / Mercado) | `main.orders_medallion_dev.gold_orders_daily` | `country_code` | `public-reference` | 1 mercado ISO-2 por country_code |
| **FiscalCalendar** (Calendário Fiscal) | `main.orders_medallion_dev.gold_orders_daily` | `order_date` | `public-reference` | 1 dia de calendário por order_date |
| **ExecutiveOrdersSummary** (Resumo Executivo de Pedidos (Gold)) | `main.orders_medallion_dev.gold_orders_daily` | `order_date,country_code` | `internal-financial` | 1 linha por order_date × country_code (somente pedidos COMPLETED) |

---

## 2. Glossário de Negócio & Sinônimos (PT-BR / EN → UC Metric View)

| Métrica Canônica (`MEASURE()`) | Nome em Português | Owner | Sinônimos Aceitos (Genie / Busca) | Definição Oficial |
| :--- | :--- | :--- | :--- | :--- |
| **Gross Revenue** | Receita Bruta | `finance-analytics` | `receita bruta`, `faturamento bruto`, `gross revenue`, `valor bruto` | Soma do valor bruto dos pedidos concluídos antes de descontos. |
| **Net Revenue** | Receita Líquida | `finance-analytics` | `receita líquida`, `receita liquida`, `faturamento líquido`, `faturamento` | Soma do valor líquido dos pedidos concluídos após descontos. |
| **Completed Orders** | Pedidos Concluídos | `commercial-ops` | `pedidos concluídos`, `pedidos`, `volume de pedidos`, `quantidade de pedidos` | Contagem de pedidos com status COMPLETED (exclui CANCELLED e REFUNDED). |
| **Average Ticket** | Ticket Médio Líquido | `commercial-ops` | `ticket médio`, `ticket medio`, `average ticket`, `valor médio por pedido` | Razão composável entre Receita Líquida e Pedidos Concluídos. |
| **Net Margin %** | Margem Líquida % | `finance-analytics` | `margem líquida`, `margem liquida`, `margem`, `rentabilidade` | Percentual da receita bruta preservada após descontos (Net Revenue / Gross Revenue). |
| **Net Revenue YTD** | Receita Líquida Acumulada no Ano (YTD) | `finance-analytics` | `ytd`, `acumulado no ano`, `receita acumulada`, `net revenue ytd` | Acumulado de receita líquida dentro do ano fiscal corrente, reiniciando em 01/Jan. |
| **Discount Amount** | Total de Descontos | `pricing-governance` | `desconto`, `descontos`, `total de descontos`, `abatimento` | Diferença composável entre Receita Bruta e Receita Líquida. |
| **Discount Rate %** | Taxa de Desconto % | `pricing-governance` | `taxa de desconto`, `percentual de desconto`, `discount rate`, `% desconto` | Percentual médio de desconto concedido sobre a Receita Bruta. |
| **Gross Ticket** | Ticket Médio Bruto | `pricing-governance` | `ticket bruto`, `ticket médio bruto`, `gross ticket` | Razão composável entre Receita Bruta e Pedidos Concluídos antes de descontos. |
| **Gross Revenue (BRL)** | Receita Bruta Consolidada (BRL) | `finance-analytics` | `receita bruta brl`, `faturamento bruto em reais`, `gross revenue brl` | Receita bruta consolidada em Real (BRL) pela taxa histórica da data do pedido via reference_fx.bcb_ptax_daily_rates — BCB PTAX (USD) e Frankfurter/BCE (MXN). |
| **Net Revenue (BRL)** | Receita Líquida Consolidada (BRL) | `finance-analytics` | `receita líquida brl`, `receita consolidada em reais`, `faturamento líquido brl`, `net revenue brl` | Receita líquida consolidada em Real (BRL) pela taxa histórica da data do pedido via reference_fx.bcb_ptax_daily_rates — BCB PTAX (USD) e Frankfurter/BCE (MXN). |
| **Discount Amount (BRL)** | Total de Descontos Consolidado (BRL) | `pricing-governance` | `desconto brl`, `descontos em reais`, `discount amount brl` | Total de descontos consolidado em Real (BRL) — BCB PTAX (USD) e Frankfurter/BCE (MXN). |
| **Average Ticket (BRL)** | Ticket Médio Consolidado (BRL) | `finance-analytics` | `ticket médio brl`, `ticket médio em reais`, `average ticket brl` | Ticket médio consolidado em Real (BRL) — BCB PTAX (USD) e Frankfurter/BCE (MXN). |

---

## 3. Perguntas Certificadas para Databricks Genie Agent

- **Qual foi a receita líquida, desconto total e margem líquida por país?**
  ```sql
  SELECT `Country Code`, MEASURE(`Net Revenue`) AS net_revenue, MEASURE(`Discount Amount`) AS discount_amount, ROUND(MEASURE(`Net Margin %`) * 100, 2) AS net_margin_pct FROM main.orders_medallion_dev.orders_executive_metrics GROUP BY ALL ORDER BY net_revenue DESC;
  ```
- **Qual o ticket médio líquido e bruto no Brasil em 2026?**
  ```sql
  SELECT `Country Code`, ROUND(MEASURE(`Average Ticket`), 2) AS avg_ticket, ROUND(MEASURE(`Gross Ticket`), 2) AS gross_ticket, MEASURE(`Completed Orders`) AS orders FROM main.orders_medallion_dev.orders_executive_metrics WHERE `Country Code` = 'BR' AND `Order Year` = 2026 GROUP BY ALL;
  ```
- **Como evoluiu a receita líquida acumulada no ano (YTD) por data?**
  ```sql
  SELECT `Order Year`, `Order Date`, MEASURE(`Net Revenue`) AS net_revenue, MEASURE(`Net Revenue YTD`) AS net_revenue_ytd FROM main.orders_medallion_dev.orders_executive_metrics GROUP BY ALL ORDER BY `Order Date`;
  ```

---

## 4. Como Validar & Consultar via Ontologia

```bash
# 1. Validar Score de Prontidão e sincronia dos artefatos exportados (exige 100/100)
python3 scripts/ontology-engine.py validate --repo-root .

# 2. Resolver uma pergunta em português diretamente para SQL MEASURE() governado
python3 scripts/ontology-engine.py resolve --repo-root . --query "qual o faturamento líquido, desconto e margem no Brasil em 2026?"
```
