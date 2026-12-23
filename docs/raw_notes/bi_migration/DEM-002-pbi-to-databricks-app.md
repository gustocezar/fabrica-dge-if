# DEM-002 — Migração Power BI (`OrdersExecutive`) → Unity Catalog Metric View + Databricks App React

## Contexto de Negócio
O dashboard executivo de pedidos (`bi/orders_executive`, em PBIP/TMDL + PBIR `2.15.0`) hoje depende de camada semântica local em DAX sobre `gold_orders_daily`. O negócio quer:
1. Centralizar todas as 6 métricas executivas (`Gross Revenue`, `Net Revenue`, `Completed Orders`, `Average Ticket`, `Net Margin %`, `Net Revenue YTD`) em uma **Unity Catalog Metric View** governada (YAML `1.1`, `MEASURE()` composável, deploy versionado via DABs SQL Job) para reutilização consistente em SQL, Genie e Apps.
2. Disponibilizar um **Databricks App em React/TypeScript** (`apps/orders_bi_app/`) com `config/metric-views/definitions.json`, filtros interativos por País e Ano, cards KPI executivos, gráfico de Receita por País e painel de transparência/linhagem (**DAX Original → Metric View SQL**).

## Requisitos Obrigatórios & Critérios de Aceite
- **Paridade Numérica (L2):** divergência `0.00%` (`<= 0.01%`) entre as 6 medidas DAX do `bi/orders_executive` e a avaliação da Unity Catalog Metric View sobre o dataset de referência Medallion.
- **Governança Databricks (L1):** `databricks bundle validate --strict --target dev` passando sem warnings (incluindo o job DABs que aplica a Metric View SQL).
- **Segurança & FinOps:** zero credenciais hardcoded, `executor: "user"` (OBO) na definição da Metric View para respeitar permissões Unity Catalog, compute Serverless.
- **Qualidade UI:** estados explícitos de carregamento, vazio e erro; formatação monetária/percentual consistente; visualização auditável da query/linhagem.
