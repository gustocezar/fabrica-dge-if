# Assessment de Power BI, Portfólio de KPIs (Keep/Retire) & Raio de Impacto Ontológico

**Projeto analisado:** `orders_executive_rebuilt` · **Ontologia vinculada:** `commercial-orders` (`5` entidades)  
**Resumo do Portfólio:** `9` medidas · `KEEP: 9` · `KEEP_DEPENDENCY: 0` · `OPTIMIZE: 0` · `RETIRE_CANDIDATE: 0`  
**Melhorias detectadas:** `0` (`0` auto-corrigíveis mediante aprovação humana)

---

## 1. Matriz de Portfólio de Indicadores (Manter × Otimizar × Descontinuar)

> **Proteção de dependência:** medidas com `0` visuais diretos mas usadas por outras medidas DAX (ex.: `Gross Revenue` usada por `Net Margin %` e `Discount Amount`) são classificadas como **`KEEP_DEPENDENCY`** e protegidas contra remoção acidental.

| Indicador (TMDL) | Termo Ontologia (PT-BR) | Owner | Visuais PBIR | Medidas Dependentes | Na UC Metric View | Recomendação |
| :--- | :--- | :--- | :---: | :--- | :---: | :---: |
| **Average Ticket** | Ticket Médio Líquido | `commercial-ops` | `2` | — | `SIM` | **`KEEP`** |
| **Completed Orders** | Pedidos Concluídos | `commercial-ops` | `3` | `Average Ticket`, `Gross Ticket` | `SIM` | **`KEEP`** |
| **Discount Amount** | Total de Descontos | `pricing-governance` | `3` | `Discount Rate %` | `SIM` | **`KEEP`** |
| **Discount Rate %** | Taxa de Desconto % | `pricing-governance` | `3` | — | `SIM` | **`KEEP`** |
| **Gross Revenue** | Receita Bruta | `finance-analytics` | `1` | `Net Margin %`, `Discount Amount`, `Discount Rate %`, `Gross Ticket` | `SIM` | **`KEEP`** |
| **Gross Ticket** | Ticket Médio Bruto | `pricing-governance` | `1` | — | `SIM` | **`KEEP`** |
| **Net Margin %** | Margem Líquida % | `finance-analytics` | `3` | — | `SIM` | **`KEEP`** |
| **Net Revenue** | Receita Líquida | `finance-analytics` | `6` | `Average Ticket`, `Net Margin %`, `Net Revenue YTD`, `Discount Amount` | `SIM` | **`KEEP`** |
| **Net Revenue YTD** | Receita Líquida Acumulada no Ano (YTD) | `finance-analytics` | `2` | — | `SIM` | **`KEEP`** |

---

## 2. Backlog de Melhorias (Performance, Lógica DAX & Portfólio)

Para aplicar melhorias automaticamente, edite `decision: approved` no arquivo YAML de backlog e rode `scripts/pbi-assessment.py apply-approved`.

| ID | Regra | Severidade | Alvo | Auto-Fix | Decisão | Diagnóstico |
| :--- | :--- | :---: | :--- | :---: | :---: | :--- |
| — | — | — | — | — | — | Nenhum desvio de lógica, performance ou medida órfã detectado! |

---

## 3. Novas Dimensões Sugeridas pela Ontologia

| Nova Dimensão | Expressão UC Metric View | Entidade Ontológica | Benefício |
| :--- | :--- | :--- | :--- |
| **Order Month** | `DATE_FORMAT(order_date, 'yyyy-MM')` | `FiscalCalendar` | Habilita comparativo mensal (MoM) no Power BI, UC Metric View, Genie e React. |

---

## 4. Como Executar o Ciclo Fechado (Assessment → Aprovação → Auto-Fix → Regressão)

```bash
# 1. Gerar Assessment + Backlog Aprovável
python3 scripts/pbi-assessment.py assess --repo-root . --project-dir bi/orders_executive_rebuilt \
  --out-plan docs/POWERBI-ASSESSMENT-BACKLOG.yaml --out-md docs/POWERBI-ASSESSMENT-REPORT.md

# 2. (Humano revisa e altera `decision: approved` nos itens desejados)
# 3. Aplicar SOMENTE os itens aprovados + rodar Regressão automática (0% drift)
python3 scripts/pbi-assessment.py apply-approved --repo-root . --project-dir bi/orders_executive_rebuilt \
  --plan docs/POWERBI-ASSESSMENT-BACKLOG.yaml

# 4. Rodar demonstração ponta a ponta isolada (com injeção de falhas + aprovação + auto-fix + 0% drift)
python3 scripts/pbi-assessment.py demo-closed-loop --repo-root .
```
