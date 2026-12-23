# Power BI-as-Code — Documentação de Testes de Regressão, Mutação e Recriação (Dados Fakes)

> **Política de Privacidade:** Todos os exemplos versionados neste repositório utilizam **100% dados sintéticos (fakes)** (`BR`, `US`, `MX`, `2025–2026`). Nenhum arquivo `.pbit`/`.pbix` real de cliente entra no Git.

---

## 1. Resumo Executivo dos Testes Executados

| Suite / Gate | Ambiente Validado | Escopo Provado | Resultado |
| :--- | :--- | :--- | :---: |
| **R1 — Baseline Estrutural & Layout** | macOS · Linux Docker · GitHub Actions | `pbi-tmdl-gate.py --strict`, UTF-8 sem BOM, PBIR `2.15.0`, `0` colisões e `0` estouros de canvas | **PASS** |
| **R2 — Mutação Controlada + Novos KPIs** | macOS · Linux Docker · GitHub Actions | Altera `Net Margin %` + adiciona `Discount Amount` e `Discount Rate %`; prova **0,00% drift** nas 5 medidas intocadas | **PASS** |
| **R3 — Fault Injection: Quebra & DAX Antipattern** | macOS · Linux Docker · GitHub Actions | Deleta medida usada por visual e injeta `/` bruto; prova que o gate bloqueia (`R1_STRUCTURAL`, `R2_BREAKING_REMOVAL`) | **BLOQUEADO OK** |
| **R4 — Fault Injection: Colisão de Layout** | macOS · Linux Docker · GitHub Actions | Sobrepõe dois cards e estoura `width > 1280px`; prova bloqueio (`R3_LAYOUT`) | **BLOQUEADO OK** |
| **R5 — Fault Injection: Drift Numérico Silencioso** | macOS · Linux Docker · GitHub Actions | Altera `Net Revenue` (`* 0.95`) sem `--expected-changed`; prova bloqueio (`R4_NUMERICAL_DRIFT`, `20` desvios) | **BLOQUEADO OK** |
| **R6 — Recriação Completa (Indicadores + Toolkit + Gráficos + Tooltip)** | macOS · Linux Docker · GitHub Actions | Recria PBIP/TMDL + PBIR `2.15.0` completo (`bi/orders_executive_rebuilt/`), empacota `.pbip.zip` e `.pbit` UTF-16LE sem `SecurityBindings` e faz roundtrip | **PASS** |
| **Paridade DAX ↔ UC Metric View (YAML 1.1)** | macOS · Linux Docker · Databricks Cloud | `30/30` comparações multi-fatia (`ALL`, `BR`, `US`, `MX`, `2026`) com `max_diff_pct = 0.00%` | **PASS** |

---

## 2. Exemplo Versionado com Dados Fakes (`bi/orders_executive` → `bi/orders_executive_rebuilt`)

### 2.1 Dataset Sintético (Fake) de Referência

| `order_date` | `order_year` | `country_code` | `completed_orders` | `gross_revenue` | `net_revenue` | `discount_amount` |
|---|---:|:---:|---:|---:|---:|---:|
| `2025-11-12` | `2025` | `BR` | `1,180` | `430,000.00` | `382,700.00` | `47,300.00` |
| `2025-12-05` | `2025` | `US` | `810` | `340,000.00` | `306,000.00` | `34,000.00` |
| `2026-01-15` | `2026` | `BR` | `640` | `248,000.00` | `223,200.00` | `24,800.00` |
| `2026-01-20` | `2026` | `US` | `470` | `202,000.00` | `183,820.00` | `18,180.00` |
| `2026-02-10` | `2026` | `MX` | `510` | `190,000.00` | `169,100.00` | `20,900.00` |
| `2026-02-18` | `2026` | `BR` | `780` | `292,000.00` | `262,800.00` | `29,200.00` |
| `2026-02-22` | `2026` | `US` | `510` | `218,000.00` | `198,380.00` | `19,620.00` |
| **Total (`ALL`)** | **2025–2026** | **3 países** | **`4,900`** | **`1,920,000.00`** | **`1,726,000.00`** | **`194,000.00`** |

### 2.2 Comparativo Antes × Depois (Manipulação 100% via Código, sem Power BI Desktop)

| Dimensão PBIP / PBIR `2.15.0` | Baseline (`bi/orders_executive`) | Recriado (`bi/orders_executive_rebuilt`) | Mudança Governada |
| :--- | :---: | :---: | :--- |
| **Páginas PBIR** | `1` (`overview`) | `2` (`overview` + `kpi_tooltip`) | `+1` **Página oficial de Tooltip (`type: Tooltip`, `320×240`)** |
| **Medidas DAX (`.tmdl`)** | `6` (`1` não usada) | `9` (`0` não usadas) | Alterada `Net Margin %` (`0.00%`) + adicionadas `Discount Amount`, `Discount Rate %` e `Gross Ticket` |
| **Cards KPI (`cardVisual`)** | `5` | `8` | `+3` cards posicionados com auto-expansão vertical do canvas (`height: 1616px`) |
| **Toolkit de Filtros (`slicer`)** | `0` | `2` | `slc01country0000001` (`country_code`) + `slc02year0000000002` (`order_year`) |
| **Gráficos PBIR `2.15.0`** | `1` (`barChart`) | `5` (`barChart`, `lineChart`, `clusteredColumnChart`, `donutChart`, `tableEx`) | `+4` gráficos com `visualTooltip` apontando para `kpi_tooltip` |
| **Visual de Tooltip (`multiRowCard`)** | `0` | `1` (`tt01kpitooltip00001`) | Exibe `Net Revenue`, `Net Margin %`, `Discount Amount` e `Discount Rate %` |
| **Erros `--strict` / Colisões Layout / Drift** | `0 / 0 / 0%` | `0 / 0 / 0%` | **0 regressões** (100% aprovado) |

### 2.3 Preview Interativo Web (com Dados Fakes, Gráficos, Filtros e Tooltips)
- Abra [docs/architecture/pbi-rebuilt-fake-demo.html](architecture/pbi-rebuilt-fake-demo.html) no navegador para interagir com os filtros (`País` × `Ano`), ver os 9 KPIs, os 3 novos gráficos (**Linha**, **Colunas Agrupadas** e **Donut**) com **Tooltip flutuante** ao passar o mouse e a evidência de regressão antes × depois.

---

## 3. Como Reproduzir Todos os Testes (Local ou Docker Linux)

```bash
# 1. Validar o PBIP baseline e o PBIP recriado (com gráficos, slicers e tooltip)
python3 scripts/pbi-tmdl-gate.py --project-dir bi/orders_executive --strict
python3 scripts/pbi-tmdl-gate.py --project-dir bi/orders_executive_rebuilt --strict

# 2. Comparar regressão Baseline vs Recriado (0 regressões, 0 colisões, 0% drift)
python3 scripts/pbi-regression.py diff \
  --baseline-dir bi/orders_executive \
  --candidate-dir bi/orders_executive_rebuilt \
  --expected-changed "Net Margin %"

# 3. Rodar a suíte completa R1–R6 (inclui Fault Injection negativo e roundtrip .pbit/.pbip)
python3 scripts/pbi-regression.py run-suite --project-dir bi/orders_executive

# 4. Rodar todos os 8 gates dentro do Container Linux Docker
docker compose run --rm qa
```
