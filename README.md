<p align="center">
  <img src="assets/macro-flow-agentic.svg" alt="Macro Fluxo Agêntico Animado — Fábrica Databricks DGE-IF (Layers, Módulos, Skills, Gates e 12 Entregáveis)" width="100%" />
</p>

<h1 align="center">Fábrica Agêntica DGE-IF — Projetos de Dados em Databricks (v6.1.0)</h1>

<p align="center">
  <strong>Intenção governada por humanos, arquitetura deliberada, execução delegada a agentes, governança DevOps/FinOps, status semanal automático e conclusão provada por evidências físicas.</strong>
</p>

<p align="center">
  <a href="LICENSE"><img alt="License: MIT" src="https://img.shields.io/badge/License-MIT-blue?style=flat-square" /></a>
  <a href="docs/architecture/00-central-apresentacoes.html"><img alt="Release v6.1.0" src="https://img.shields.io/badge/Release-v6.1.0%20M%E2%86%92UC%20%2B%20Data%20Binder%20%2B%20DAX%20Planner%20%2B%20v6.0.0-3FB950?style=flat-square" /></a>
  <img alt="Databricks DABs Strict OK" src="https://img.shields.io/badge/Databricks%20DABs-Strict%20OK%20(dev%2Fhml%2Fprod)-FF3621?style=flat-square" />
  <img alt="Azure DevOps + GitHub Actions" src="https://img.shields.io/badge/DevOps-Azure%20DevOps%20%2B%20GH%20Actions-0078D7?style=flat-square" />
  <img alt="FinOps Gate PASS" src="https://img.shields.io/badge/FinOps%20Gate-Serverless%20%2B%20Tags%20INV--04-E8B84B?style=flat-square" />
</p>

---

## Resumo Executivo (`v6.1.0`, evoluindo `v5.4.0` → `v5.5.0` → `v5.6.2` → `v6.0.0`)

A **Fábrica Agêntica DGE-IF** transforma um pedido de negócio em **entregas auditáveis de dados, BI e IA no Databricks** — sem código fora de contrato, sem aproximações silenciosas em DAX/SQL/FX e sem marcar `done` sem evidência executada. Na **`v6.1.0`**, inclui **Mapeador Assistido Power Query M → Unity Catalog** (`powerquery_uc_mapper.py`, sempre aguardando confirmação), **Data Binder Validado** (`scripts/pbi-bind-data.py` ligando `dados.json` a 4 temas HTML + `BoundDashboardData.ts` com bloqueio de truncamento/`NaN`) e **Planejador Assistido de DAX Complexo** (`dax_assisted_planner.py`: ponte `M:N`, CTE 2 etapas `SUMX` e `RANKX`/`Top N`, mantendo `pending` até aprovação humana).

- **Entrada única de apresentações:** abra **[Central Unificada de Apresentações (`00-central-apresentacoes.html`)](docs/architecture/00-central-apresentacoes.html)** para explorar o fluxograma agêntico animado e navegar para todos os decks específicos (**Deck 01 ao Deck 06 + Demo HTML Power BI**) no mesmo visualizador.
- **Comprovado por execução real (`v6.0.0`):** CI GitHub Actions **2/2 GREEN** (`ruff`, `pytest` incl. PySpark 4.0.5 local, Flow Gate, Auditoria de Evidências DGE, Gitleaks `v8.30.1` e **Linux Docker QA 12/12**), deploy DABs + orquestrador + Portal Unificado `v6.0.0` ao vivo no Databricks **`dev`** (**`17/17` checks DQ PASS** incl. `freshness_within_sla_24h: true` em `0.0234h`), **paginação multi-chunk real** em SQL Warehouse (`dbx-sql-executor.py`: `3` chunks / `15.000` linhas, `truncated: false`) e QA visual no navegador (`0` erros JS/HTTP).
- **Explicitamente não verificado hoje:** deploy/jobs ao vivo em **`hml`** e **`prod`** (validados via `bundle validate --strict` e resolução de config) e renovação futura da prova Genie (`docs/GENIE-PARITY-PROOF.json` intacta e válida até ~`07/01/2027 21:04` BRT).

---

## Índice Central — Principais Arquivos & Apresentações

### Apresentações Interativas (Hub Unificado + Decks Específicos)
- **[Central Unificada de Apresentações (`docs/architecture/00-central-apresentacoes.html`)](docs/architecture/00-central-apresentacoes.html)** — **Ponto de entrada único** com índice central, mini-fluxograma animado e viewer integrado para todos os decks abaixo:
  - **[Deck 06 — Entregáveis Finais, Fluxograma Agêntico & Guia por Persona (`DE · DA · AI · FDE`)](docs/architecture/06-entregaveis-fluxo-agentico-personas.html)**
  - **[Deck 05 — Visão Executiva Animada sem Código (Diretoria & Negócio)](docs/architecture/05-visao-executiva-sem-codigo-modulos-e-fluxos.html)**
  - **[Deck 04 — Mapa Técnico de Módulos, Comandos & Vereditos](docs/architecture/04-modulos-conversas-comandos-e-resultados.html)**
  - **[Deck 03 — Como a Fábrica Funciona na Prática no Databricks](docs/architecture/03-funcionamento-fabrica-agentica-databricks.html)**
  - **[Deck 01 — Fluxo Executivo DGE-IF (Intentwise + Grafo de Entregas)](docs/architecture/01-fluxo-entrega-dge-if.html)**
  - **[Deck 02 — Fluxo Executivo EDD (Task-Spec HMAC + Converge)](docs/architecture/02-fluxo-entrega-edd-converge.html)**
  - **[Demo Interativa HTML — Power BI Recriado via Código](docs/architecture/pbi-rebuilt-fake-demo.html)**

### Principais Arquivos, Contratos, Código & Runbooks
| Área | Arquivo / Caminho | Função |
| :--- | :--- | :--- |
| **Especificação & Operação** | [docs/spec/FACTORY_SPEC.md](docs/spec/FACTORY_SPEC.md) · [docs/spec/factory-blueprint.yaml](docs/spec/factory-blueprint.yaml) · [docs/USER-PLAYBOOK.md](docs/USER-PLAYBOOK.md) · [docs/OPERATIONAL_RUNBOOK.md](docs/OPERATIONAL_RUNBOOK.md) | Norma RFC 2119, manifesto machine-readable, guia rápido/RACI e runbook diário |
| **Auditoria & Status Semanal** | [docs/RELEASE-v5.0-AUDIT.md](docs/RELEASE-v5.0-AUDIT.md) · [docs/RETROACTIVE-WORK-LEDGER.md](docs/RETROACTIVE-WORK-LEDGER.md) · [docs/reports/weekly/latest-technical-status.md](docs/reports/weekly/latest-technical-status.md) | Auditoria factual, tabela pós-reescrita 31/12/2026 e status semanal automático |
| **Engenharia Databricks & FX** | [databricks.yml](databricks.yml) · [src/databricks_factory/pipelines/orders_sdp.py](src/databricks_factory/pipelines/orders_sdp.py) · [src/databricks_factory/metrics/bcb_ptax_sync.py](src/databricks_factory/metrics/bcb_ptax_sync.py) · [src/databricks_factory/contracts/orders_contract.yaml](src/databricks_factory/contracts/orders_contract.yaml) | DABs multi-ambiente, Lakeflow SDP Auto CDC + Quarentena + PII-free, FX 730d e contrato YAML |
| **Semântica, Ontologia & Genie** | [src/databricks_factory/metrics/orders_executive.metric_view.sql](src/databricks_factory/metrics/orders_executive.metric_view.sql) · [ontology/orders_ontology.yaml](ontology/orders_ontology.yaml) · [docs/ONTOLOGY-AND-GENIE-READINESS.md](docs/ONTOLOGY-AND-GENIE-READINESS.md) · [docs/GENIE-PARITY-PROOF.md](docs/GENIE-PARITY-PROOF.md) | UC Metric View YAML 1.1, ontologia corporativa + JSON-LD + Genie Space e prova 5 pontas |
| **Power BI, React Data Show & Portal** | [scripts/pbi-migration-orchestrator.py](scripts/pbi-migration-orchestrator.py) · [docs/COPILOT-CLI-MIGRATION-RUNBOOK.md](docs/COPILOT-CLI-MIGRATION-RUNBOOK.md) · [apps/orders_bi_app/src/App.tsx](apps/orders_bi_app/src/App.tsx) · [apps/factory_portal/deploy-databricks-app.sh](apps/factory_portal/deploy-databricks-app.sh) | Orquestrador Power BI-as-Code, tradutor DAX/M, Orders BI App (5 visões Data Show) e Portal Dual 1-slot |
| **Qualidade, FinOps & Governança CI** | [src/databricks_factory/quality/dq_runner.py](src/databricks_factory/quality/dq_runner.py) · [src/databricks_factory/finops/finops_gate.py](src/databricks_factory/finops/finops_gate.py) · [scripts/validate-factory-flow-gate.py](scripts/validate-factory-flow-gate.py) · [scripts/validate-dge-evidences.py](scripts/validate-dge-evidences.py) | Gate DQ 17 checks reais, FinOps Serverless/tags/billing, Flow Gate e auditoria de evidências |

---

## O que o Framework Entrega — 12 Entregáveis Finais

Além de Power BI, HTML, React, Genie, Databricks Apps e pipelines de dados, o framework pode compor a entrega final com **12 blocos modulares** combinados conforme o contrato da demanda:

| # | Entregável Final | O que contém na prática | Artefato / Comando Principal | Personas |
| :-: | :--- | :--- | :--- | :--- |
| **1** | **Pipelines Medallion Lakeflow (SDP + Auto CDC)** | Bronze (Auto Loader) → Silver (dedup `updated_at` UTC, PII-free) → Quarentena categórica → Gold/Gold BI com FX histórico 730d | `src/databricks_factory/pipelines/orders_sdp.py` · `bcb_ptax_sync.py` | DE · FDE |
| **2** | **Contratos de Dados YAML + Gate DQ (17 Checks)** | Regras declaradas (PK, `not_null`, moedas/status, `NaN/Inf`, Bronze↔Silver↔Gold↔Gold BI↔FX 730d, PII, SLA 24h) executadas em tabelas reais | `orders_contract.yaml` · `dq_runner.py --mode tables` | DE · DA |
| **3** | **Unity Catalog Metric Views (YAML 1.1)** | Camada semântica única no Unity Catalog parametrizada (`dev`/`hml`/`prod`) com `MEASURE(...)` e consolidação em BRL | `orders_executive.metric_view.sql` · `metric_parity.py` | DE · DA · AI |
| **4** | **Ontologia Semântica + Pacote Databricks Genie** | Glossário PT-BR/EN (`YAML` + W3C `JSON-LD`), LGPD, `genie_space_bundle.json` (anti-soma multimoneda) e prova de paridade 5 pontas | `ontology/orders_ontology.yaml` · `ontology-engine.py` | AI · DA · FDE |
| **5** | **Power BI-as-Code (`PBIP`/`TMDL`/`PBIR 2.15` + `.pbit`)** | Extração lossless de `.pbix`/`.pbit`, evolução via código com **Layout Lock**, regressão R1–R6 e empacotamento `.zip`/`.pbit` | `bi/orders_executive/` · `pbi-pbit-studio.py` · `pbi-regression.py` | DA · FDE |
| **6** | **Tradutor DAX/Power Query M + Executor SQL Retomável** | Tradução DAX multi-tabela (CTEs, `\|\|`/`&&`, `DATE`, crases) e calendários M sem falso `translated` + executor Databricks stdin/UTF-8 com chunks | `dax_translator.py` · `powerquery_m.py` · `dbx_sql_executor.py` | DE · DA · FDE |
| **7** | **Orders BI App (React + Apache ECharts + Data Show 5 Visões)** | Painel moderno com 5 visões sobre pedidos & finanças (Executivo, P&L Waterfall + Gauge, Operacional, Agêntico IA com Radar 3 eixos, Auditoria SQL) via OBO | `apps/orders_bi_app/` (`src/components/datashow/`) | DA · FDE |
| **8** | **Portal Unificado Dual em Databricks Apps (1 Slot)** | App web com SSO/RBAC SCIM reunindo Fábrica de Dados + Estúdio Power BI + `.pbit` Studio em memória + persistência em UC Volume | `apps/factory_portal/` · `deploy-databricks-app.sh` | DE · DA · FDE |
| **9** | **Espelho HTML Standalone Interativo (Zero Publish)** | Protótipo HTML com filtros ligados no DOM, paginação >50k e preview local UTF-8 sem publicar no Power BI Service | `pbi-to-html.py` · `interactive_filters.py` · `pbi-preview-server.py` | DA · FDE |
| **10** | **Infraestrutura DABs (`dev`/`hml`/`prod`) + FinOps** | Bundles Serverless-first, tags obrigatórias `INV-04`, verificação de consumo `system.billing.usage` (alerta ≥ 80%) e alertas por e-mail | `databricks.yml` · `resources/*.yml` · `finops_gate.py` | DE · FDE |
| **11** | **CI/CD, Segurança, Docker QA 12/12 & Kit Windows** | GitHub Actions + Azure DevOps, `ruff`, `pytest`/PySpark, `gitleaks v8.30.1`, Flow Gate, Evidências DGE / Task-Spec HMAC e `run-local-gates.ps1` | `.github/workflows/` · `azure-pipelines.yml` · `docker-qa.sh` | DE · AI · FDE |
| **12** | **Relatórios Semanais, Outcome Briefs & Central de Apresentações** | Status semanal automático (Markdown técnico + slides executivos) e Hub Unificado de apresentações animadas (`00` + `01`–`06`) | `generate-weekly-status.py` · `docs/architecture/00-central-apresentacoes.html` | Todos · Gestão |

---

## Fluxograma Agêntico — Integração de Layers, Módulos, Skills & Gates (DE · DA · AI · FDE)

```mermaid
flowchart LR
    S1["L1 • Intake & Raio<br/>intake-inventory (SHA-256)<br/>preflight-check · whyloom impact"]
    G1{{"Gate 1 • Escopo & Raiz Git"}}
    S2["L2 • Contrato & Selo<br/>/intentwise (IW-*) · DGE NODE-*<br/>ou Task-Spec HMAC Tier 1"]
    G2{{"Gate Humano • Sign-Off"}}
    S3["L4 • Medallion & FX 730d<br/>databricks-pipelines · Auto CDC<br/>Quarentena · DABs Serverless"]
    S4["L4/L3 • Semântica & IA<br/>UC Metric View YAML 1.1<br/>Ontologia JSON-LD · Genie"]
    S5["L4/L1 • Power BI & Apps<br/>PBIP/PBIR · DAX/M · HTML<br/>Data Show (5V) · Portal Dual"]
    G3{{"Gate Técnico • TDD + Paridade"}}
    S6["L5 • Provas & Segurança<br/>DQ 17x · FinOps · Gitleaks<br/>Flow Gate · Docker QA 12/12"]
    G4{{"Gate CI • 2/2 GREEN"}}
    S7["L1 • Release & Handoff<br/>Deploy Autorizado · Outcome Brief<br/>Status Semanal · Hub Decks"]

    S1 --> G1 --> S2 --> G2
    G2 --> S3 --> S4 --> S5 --> G3 --> S6 --> G4 --> S7
    S7 -. "Memória: Whyloom DEC-* · Learnings · Archflow" .-> S1
```

### Integração de Layers / Módulos / Skills — Quando Usar e Como Passar ao Próximo Gate

| Layer / Estágio | Módulos & Skills | O que faz | Melhor momento para usar | O que se espera (Saída) | Como ir para o próximo Gate |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **L1 • Intake & Contexto** | `intake-inventory.py`, `preflight-check.py`, `whyloom context/impact`, `databricks-data-discovery` | Triagem SHA-256 (0 LLM) de notas/`.pbix`/`.pbit`, checagem de raiz Git e raio de impacto. | Início de toda demanda, migração Power BI ou onboarding brownfield. | `docs/raw_notes/DEM-*.md` + inventário SHA-256 + lista de `DEC-*` afetadas. | `git_root_safe: true` e escopo de negócio sem lacunas bloqueantes. |
| **L2 • Contrato & Selo** | `/intentwise` (`validate_contract.py`), `dge` CLI, `taskspec gate --stamp`, `validate-factory-flow-gate.py` | Transforma intenção em contrato verificável (`IW-*` + `NODE-*` ou Task-Spec HMAC Tier 1) travando escopo. | **Sempre antes** de editar `src/`, `scripts/`, `apps/`, `resources/` ou `tests/`. | Contrato `APPROVED` / Task-Spec `TIER=1` commitado antes do código. | **Gate Humano:** aprovação explícita + `validate_contract.py = VALID` / `TIER=1`. |
| **L4 • Medallion & FX** | `databricks-pipelines`, `databricks-dabs`, `databricks-serverless`, `orders_sdp.py`, `bcb_ptax_sync.py` | Implementa Auto CDC UTC, quarentena categórica, allowlist PII e FX histórico 730d Serverless-safe. | Criação/evolução de tabelas Bronze/Silver/Gold, regras de PII ou conversão cambial. | Código PySpark + contrato YAML + DABs parametrizado (`dev`/`hml`/`prod`). | TDD `RED → GREEN` em PySpark 4.0.5 + `databricks bundle validate --strict`. |
| **L4/L3 • Semântica & Genie** | `databricks-metric-views`, `databricks-genie-agents`, `ontology-engine.py`, `metric_parity.py`, `genie-parity-validator.py` | Publica UC Metric View YAML 1.1, exporta Ontologia/Genie Space e mede paridade multi-pontas. | Indicadores consumidos com 0% drift em Power BI, Apps React e linguagem natural Genie. | `orders_executive.metric_view.sql`, `orders_ontology.jsonld` e `genie_space_bundle.json`. | `metric_parity` (30/30) + `ontology-engine` (100/100) + prova Genie válida (`<7d`). |
| **L4/L1 • Power BI & Apps** | `databricks-apps`, `databricks-app-design`, `pbi-migration-orchestrator.py`, `dax_translator.py`, `pbi-regression.py`, Data Show | Extrai `.pbix`/`.pbit`, traduz DAX/M sem falso `translated`, gera HTML e serve BI App (5 visões) + Portal Dual. | Migração de Power BI, novos KPIs com Layout Lock ou entrega de App executivo no Databricks. | `bi/orders_executive_rebuilt/`, `apps/orders_bi_app/dist/`, HTML preview e Portal. | `pbi-tmdl-gate --strict` + `R1–R6` + `tsc --noEmit && vite build` + reconciliação 4P. |
| **L5 • Provas, FinOps & CI** | `dq_runner.py`, `finops_gate.py`, `validate-dge-evidences.py`, `check-edd-release-readiness.py`, `gitleaks v8.30.1`, `docker-qa.sh` | Executa 17 checks em tabelas reais, tags/teto FinOps, bloqueia `pytest` falso, varre segredos e roda Docker QA 12/12. | Automático em todo PR, antes de merge/tag e em jobs agendados pós-pipeline. | Evidências físicas em disco + relatórios DQ/FinOps + **CI 2/2 GREEN**. | Zero falhas em `pytest`, `ruff`, Flow Gate, Evidências/Readiness, Gitleaks e Docker QA. |
| **L1 • Release & Handoff** | `deploy-databricks-app.sh`, `generate-weekly-status.py`, `archive-delivery.sh`, `brief-spec`, Hub `00-central-apresentacoes.html` | Publica release factual, faz deploy autorizado no Databricks, gera status semanal e atualiza apresentações. | Fechamento de release, demo executiva ou handoff ao cliente/time. | Tag GitHub + App `RUNNING` + `Outcome Brief` + Hub Unificado sincronizado. | Autorização explícita de deploy + verificação visual/API ao vivo + gaps declarados. |

### Guia Prático por Persona

| Persona | Foco Principal | Entregáveis Prioritários | Melhor Momento de Entrada | Critério de Pronto (Next Gate) |
| :--- | :--- | :--- | :--- | :--- |
| **Engenheiro de Dados (DE)** | Pipelines Serverless, integridade financeira/FX, qualidade em tabelas reais, DABs e FinOps | Lakeflow SDP/Auto CDC, Quarentena, FX 730d, Contratos YAML, `dq_runner.py`, DABs `dev/hml/prod`, FinOps Gate | Estações **L1, L4 e L5** (impacto Whyloom → SDP/DABs → DQ 17 checks) | PySpark 0 fail + `dq_runner` OK + `bundle validate --strict` + FinOps PASS |
| **Analista de Dados / BI (DA)** | Fidelidade DAX ↔ UC Metric View, Power BI-as-Code sem quebrar layout e visuais confiáveis | PBIP/TMDL/PBIR + `.pbit` Studio, Layout Lock, Regressão R1–R6, Data Show (5 visões), Espelho HTML | Estações **L1, L4 e L1-BI** (fórmulas DAX → paridade 30/30 → validação visual) | `pbi-tmdl-gate --strict` + `R1–R6` + `metric_parity` 30/30 + reconciliação 4P |
| **Engenheiro de IA (AI Eng)** | Semântica para agentes (Ontologia + Genie), contratos anti-alucinação e evals determinísticos | `orders_ontology.yaml`/JSON-LD, `genie_space_bundle.json`, Intentwise/Task-Spec HMAC, Flow Gate e auditores anti-gaming | Estações **L2, L4-IA e L5** (contrato pré-código → Ontologia/Genie → CI gates) | `ontology-engine` 100/100 + Flow Gate `ok=true` + evidências/readiness 0 erros |
| **FDE (Forward Deployed Engineer)** | Velocidade com rigor em cliente: discovery, App 24/7 em 1 slot, migração BI e handoff executivo | Portal Dual Databricks Apps, Orquestrador Power BI + Runbook Copilot CLI, Kit Windows Zero-Shell, Hub de Apresentações | **Ponta a ponta (L1 → L5 → Entrega)** conectando cliente, DE, DA e AI Eng | CI `2/2` GREEN + deploy autorizado + verificação visual ao vivo + `Outcome Brief` |

### Modelos de Instalação (6 Opções) & Perfis de Compliance Autônomos

Escolha o modelo de instalação conforme o ambiente (estação local, Windows corporativo, container isolado ou nuvem Databricks). Todos partem do **Perfil 1 (`standard`)** e ajustam hooks/rastro autonomamente conforme o sistema:

| # | Modelo de Instalação | Melhor Para | Requisitos | Comando Principal | Perfil Compliance (Auto) | Status Comprovado |
| :-: | :--- | :--- | :--- | :--- | :--- | :---: |
| **1** | **Local Dev (macOS / Linux — `.venv` + Node 22)** | DE, DA, AI Eng e FDE no dia a dia com TDD rápido (`pytest`, PySpark local, Portal `:4185` e Cockpit) | Git, Python 3.11+, Node 22+, Java 17 *(opcional p/ PySpark)* | `python3 -m venv .venv && .venv/bin/pip install -e ".[dev]"` · `node apps/factory_portal/server/index.mjs` | **Perfil 1 (`standard`)** | ✅ Validado |
| **2** | **Windows Corporativo (1-Clique sem Admin + Modo Zero-Shell)** | Estações Windows sem admin ou com bloqueio de sandbox `BaseContainer` no Copilot CLI/VS Code | Windows 10/11 + Python 3.10+ *(Node opcional)* | `powershell -ExecutionPolicy Bypass -File scripts\setup-windows.ps1` · *(sem shell: `scripts\run-local-gates.ps1`)* | **Perfil 2 (`no-hooks`)** *(sem POSIX/Constrained)* | ✅ Validado *(scripts/testes)* |
| **3** | **Container Docker (`Dockerfile` + `docker-compose.yml`)** | QA Linux 1:1 com CI sem instalar stack no host, demos isoladas ou times multi-SO | Docker / Docker Desktop | `docker compose run --rm qa` · `docker compose up portal` (`:4185`) / `bi-app` (`:4180`) / `cockpit` (`:4175`) | **Perfil 1 (`standard`)** *(Linux isolado)* | ✅ Validado (`12/12`) |
| **4** | **Databricks Apps (1 Slot Corporativo 24/7)** | Time inteiro com HTTPS, SSO corporativo, OBO na Metric View, RBAC SCIM e UC Volume (`portal_state`) | Databricks CLI + `warehouse_id` | `bash apps/factory_portal/deploy-databricks-app.sh dev <PROFILE>` | **Perfil 2 (`no-hooks`)** (`databricks-apps`) | ✅ `dev` ao vivo · ⚠️ `hml`/`prod` não verif. |
| **5** | **Databricks Asset Bundles — DABs (Pipelines, FX & Jobs)** | Infraestrutura declarativa Serverless: Lakeflow SDP (Auto CDC + Quarentena), FX 730d, UC Metric View e DQ Gate | Databricks CLI + `warehouse_id` + `alert_email` | `databricks bundle validate --strict --target dev --var warehouse_id=<ID> --var alert_email=<EMAIL>` → `bundle deploy` → `bundle run` | Serverless + tags `INV-04` | ✅ `dev` ao vivo · ⚠️ `hml`/`prod` só validate |
| **6** | **CI/CD Corporativo & Ambiente DLP (`zero-trace`)** | Esteiras PR/main (GitHub Actions / Azure DevOps WIF) e ambientes com DLP rígido que vedam hooks e `stdout` bruto | GitHub Actions ou Azure DevOps (`azure-pipelines.yml`) | Ativar `.github/workflows/ci-dge-if.yml` ou `azure-pipelines.yml` · DLP: `python scripts/configure-compliance-mode.py --mode zero-trace --apply` | **Perfil 3 (`zero-trace`)** *(só `stdout_sha256`)* | ✅ CI `2/2` GREEN + TDD `15/15` |

> **Instalação modular como pacote Python (`pyproject.toml`):** use `.venv/bin/pip install -e .` (núcleo leve), `pip install -e ".[powerbi]"` (`+ pbixray` para `.pbix` binário) ou `pip install -e ".[dev]"` (suíte completa). Para **adoção em repositório já existente (*Brownfield*)**, execute `bash scripts/onboard-existing.sh` ou rode o orquestrador headless em qualquer `.pbit`/`.pbix` via `python scripts/pbi-migration-orchestrator.py --input caminho/modelo.pbit --out-dir out_preview/`.

### Perfis de Compliance Autônomos — Skills, Hooks & Rastro em Arquivo (`standard` → `no-hooks` → `zero-trace`)

A fábrica inicia sempre no **Perfil 1 (`standard`)** e escolhe autonomamente o modo mais seguro conforme o ambiente (`python scripts/configure-compliance-mode.py --mode auto [--apply]`):

| Perfil | Skills (`SKILL.md`) | Hooks (`.github/hooks/`) | Rastro em Arquivo | Quando é selecionado autonomamente |
| :--- | :---: | :---: | :--- | :--- |
| **1. `standard` *(padrão inicial)*** | Ativas | Ativos | Completo (governança no Git) | Host local/dev compatível com escrita e shell POSIX. |
| **2. `no-hooks`** | Ativas | **Arquivados reversivelmente** em `.github/hooks.disabled` (0 perda) | Completo (governança + CI) | Windows sem shell POSIX / `ConstrainedLanguage`, Databricks Apps (`FACTORY_RUNTIME=databricks-apps`) ou `FACTORY_ALLOW_HOOKS=0`. |
| **3. `zero-trace`** | Ativas | **Arquivados reversivelmente** (0 perda) | **Apenas metadados sanitizados** (`exit_code`, contagens e `stdout_sha256` — sem `stdout`/PII/tokens brutos) | `FACTORY_ALLOW_FILE_TRACE=0`, `FACTORY_PII_STRICT=1`, `CORPORATE_DLP_MODE=1`, `FACTORY_EPHEMERAL_TRACE=1` ou workspace read-only. |

---

## O que significa o nome deste repositório (`fabrica-dge-if`)?

Em português direto: **Fábrica Agêntica Guiada por Intenção e Grafo de Entregas (para Projetos de Dados em Databricks)**.

| Parte do Nome | Sigla / Origem | Significado em Português | Papel na Prática |
| :--- | :--- | :--- | :--- |
| **`fabrica`** | Fábrica Agêntica de Dados | **Esteira padronizada de engenharia de dados com IA** | Orquestra agentes, contratos, pipelines Serverless, Power BI-as-Code, FinOps e provas auditáveis de ponta a ponta. |
| **`dge`** | **D**elivery **G**raph **E**ngine | **Motor de Grafo de Entregas** | Divide cada demanda em nós rastreáveis (`NODE-*`) com dependências, integração Azure DevOps e exigência de evidência física para marcar `done`. |
| **`if`** | **I**ntent-**F**irst | **Intenção Primeiro** | Nenhuma linha de código é gerada antes de transformar o pedido de negócio em um contrato validado por humanos (`/intentwise`). |

> **Comparação rápida:** use **`fabrica-dge-if`** para **fluxo contínuo e ágil** (2 Gates humanos + Cockpit visual + Power BI-as-Code + Databricks Serverless). Para demandas regulatórias ou de criticidade máxima com revisão adversarial multi-modelo e selo HMAC, use o repositório irmão **[`fabrica-edd-converge`](https://github.com/gustocezar/fabrica-edd-converge)**.  
> **Assessment Power BI + Portfólio Keep/Retire + Auto-Fix Aprovado:** diagnóstico conectado à Ontologia com classificação de indicadores (`KEEP` / `KEEP_DEPENDENCY` / `OPTIMIZE` / `RETIRE_CANDIDATE`), raio de impacto, backlog aprovável (`decision: approved`) e auto-correção DAX com 0% drift ([Relatório de Assessment](docs/POWERBI-ASSESSMENT-REPORT.md)).
> **Camada de Ontologia & Databricks Genie Readiness (`100/100 A+`):** ontologia corporativa declarativa (`ontology/orders_ontology.yaml`, W3C JSON-LD, bundle Genie Agent, 5 entidades LGPD, 9/9 métricas com sinônimos PT-BR/EN e tradutor determinístico PT-BR → `MEASURE()` SQL — [Ontologia & Genie](docs/ONTOLOGY-AND-GENIE-READINESS.md)).
> **Governança, Linhagem Databricks & Reconciliação Autônoma 5 Pontas (incl. Genie Ao Vivo):** linhagem real coletada de `system.access.table_lineage` + geração automática de novas métricas YAML `1.1` (`9/9` `MEASURE()` ao vivo no `dbx-workshop`) + prova de **127 comparações locais executadas (99 nativas + 28 BRL; 16 puladas B3 em separado) + 9 ao vivo (Genie)** entre **Power BI ↔ UC Metric View ↔ Databricks Genie Ao Vivo (`<GENIE_SPACE_ID>`) ↔ React App ↔ HTML** ([Catálogo de Governança](docs/DATA-GOVERNANCE-CATALOG.md) · [Prova 5ª Ponta Genie](docs/GENIE-PARITY-PROOF.md)).
> **Modo Dual Ao Vivo (Localhost/Docker + Databricks Apps 24/7):** rode localmente (`docker compose up portal` ou `node apps/factory_portal/server/index.mjs` na `:4185`) **OU** use o ambiente ao vivo em **1 único slot de Databricks App** (`bash apps/factory_portal/deploy-databricks-app.sh dev dbx-workshop` → `https://fabrica-dge-portal-dev-<workspace-id>.aws.databricksapps.com`) com HTTPS/SSO corporativo, consulta OBO real na Metric View (`fallback: null`), persistência durável via **Databricks Files API em Unity Catalog Volume** (sobrevive a hibernação/cold-start), targets **`dev` / `hml` / `prod`** e **Plataforma Dual** (🏭 *Fábrica Agêntica de Dados* + 📊 *Estúdio Exclusivo Power BI*).
> **Data Show & Painel Executivo Moderno (`v5.5.0` → `v5.6.1`, evoluindo `v5.4.0`):** vitrine interativa (**Data Show**, `src/databricks_factory/powerbi/data_show.py` + `apps/orders_bi_app/src/components/datashow/`) com **5 visões analíticas sobre Pedidos & Finanças** (*Executivo*, *P&L & Margem Waterfall + Gauge sem meta fixa*, *Operacional Scatter/Bubble*, *Agêntico IA com Radar 3 eixos* e *Auditoria & SQL*) construídas com **Apache ECharts + Framer Motion + TanStack Table + Lucide** com code-splitting (`manualChunks`), UX auditado para usuário novo (KPIs acima da dobra em `1280×800`, estados vazios claros, contraste Tema Claro e ARIA), gerador `echarts_codegen.py` integrado ao orquestrador e **[Runbook Copilot CLI](docs/COPILOT-CLI-MIGRATION-RUNBOOK.md)**.
> **Motor Universal Power BI (`pbixray 0.15+`) & Hardening v5.4.0 (evolução da v5.3.1)** *(aviso: não implantar a tag imutável `v5.3.0` em `hml`/`prod` devido ao `StackOverflowError` conhecido na carga FX de 730d — corrigido na `v5.3.1`)*: extrai **`.pbix`** e **`.pbit`** lossless → TMDL/PBIR (`scripts/pbi-universal-engine.py`, Zero-Git), **Orquestrador E2E de Migração Power BI (`scripts/pbi-migration-orchestrator.py`)** unificando os 3 blocos de hardening de campo (**Bloco 1 P0**: proveniência SHA-256 + trava `SOURCE_MISMATCH`, filtros estruturados + bookmarks separados de páginas + coordenadas de grupos, executor SQL Databricks Windows-safe via stdin/UTF-8 retomável com trava >50k linhas `scripts/dbx-sql-executor.py` e preflight `UNSAFE_GIT_ROOT` `scripts/preflight-check.py`; **Bloco 2 P1**: tradutor DAX multi-tabela com `VAR`/tabelas virtuais + diagnósticos fiéis M:N/bidirecional + `USERELATIONSHIP`/`TREATAS`/`ISINSCOPE`/Top N, motor Power Query M de calendário dinâmico `DateTime.LocalNow()` → `CURRENT_DATE()`, validador estrito de referências sem chute fuzzy + grafo tipado de linhagem `confirmed`/`inferred`/`unknown` e taxonomia única anti-falso-positivo de homologação; **Bloco 3 P1/P2**: slicers simultâneos + datas editáveis, bookmarks como controles de estado + seletores dinâmicos de campo, matriz hierárquica com subtotais + paginação >50k + guarda de `dados.json`, e servidor local HTTP `127.0.0.1` UTF-8 + índice por hash + guarda anti-mojibake `scripts/pbi-preview-server.py`), trava `Layout Lock`, **Homologador DAX Read-Only SSAS/XMLA** (`FILTER_CONTEXT_MISMATCH`), **Lakeflow SDP Auto CDC (`updated_at` UTC ISO estrito + limite futuro) + Quarentena categórica + Allowlist/Máscara PII (Silver e Quarentena)**, **DQ Gate com validação aritmética BRL vs. `bcb_ptax_daily_rates` + completude Bronze → Silver/Quarentena + idade máxima FX 7d no join**, **CI com gate de fluxo obrigatório (`validate-factory-flow-gate.py`) e auditoria/reexecução de evidências DGE (`validate-dge-evidences.py --rerun`)**, **Consolidação FX histórica 730d em BRL na data do pedido (`main.reference_fx.bcb_ptax_daily_rates` — BCB PTAX USD + Frankfurter/BCE MXN, `MERGE` em lotes `VALUES` ≤ 200 linhas Serverless-safe)**, **RBAC Server-Side (SCIM `Me`)**, **`alert_email` obrigatório no deploy**, **Gitleaks v8.30.1**, **CI `databricks bundle validate --strict` (`dev`, `hml`, `prod`) + 295+ testes Pytest (superando os 243+ da v5.3.1) + Licença MIT em manifestos + Kit Windows sem Shell (`scripts/run-local-gates.ps1`) + 12/12 Docker Linux QA** e **[Relatório Factual de Auditoria](docs/RELEASE-v5.0-AUDIT.md)** · **[Ledger Retroativo](docs/RETROACTIVE-WORK-LEDGER.md)** · **[Guia Rápido + RACI](docs/USER-PLAYBOOK.md)**.
> **Validação L3 + Docker QA + Power BI Regression + Apresentações Interativas:** comprovada ao vivo em cloud Databricks (`dbx-workshop` — [evidência L3](docs/RELEASE-v2.0-L3-EVIDENCE.md)), regressão/recriação Power BI PBIR `2.15.0` ([documentação dos testes](docs/POWERBI-REGRESSION-TESTS.md) · [PBIP recriado](bi/orders_executive_rebuilt/) · [demo HTML](docs/architecture/pbi-rebuilt-fake-demo.html)), **[Apresentação Executiva Animada sem Código (Deck 05)](docs/architecture/05-visao-executiva-sem-codigo-modulos-e-fluxos.html)**, **[Mapa Técnico de Módulos & Comandos (Deck 04)](docs/architecture/04-modulos-conversas-comandos-e-resultados.html)** e reprodutível em Linux via `docker compose run --rm qa`.

---

## 1. Em 30 segundos (sem tecniquês)

Pense nesta fábrica como uma **reforma com planta aprovada, vistoria independente e manual entregue no final**:

1. **Combinar o pedido antes de construir:** o negócio descreve o que precisa em português normal; a IA pergunta só o que tem impacto real e fecha um contrato escrito. Nada começa sem aprovação.
2. **Checar a planta para não quebrar nada:** a memória do projeto mostra quais pipelines e regras já existentes podem ser afetados antes de alterar uma linha de código.
3. **Aprovar o plano de etapas (2 Gates):** a entrega é quebrada em etapas claras (Contrato → Bronze → Silver → Gold → Qualidade) e validada por humanos antes da execução autônoma.
4. **Construir e provar com testes reais:** os agentes implementam em Databricks Serverless e **não podem marcar nada como pronto** sem gravar provas físicas no disco (`bundle validate`, `pytest`, reconciliação financeira e proteção de PII).
5. **Resumo executivo e mapa visual versionado:** cada entrega fecha com um resumo padronizado (`Outcome Brief`), walkthrough animado Medallion e snapshot imutável no Git.

---

## 2. Fluxograma Moderno — Aplicabilidade do Framework em Databricks

```mermaid
flowchart LR
    subgraph L1["Layer 1 • Intake & Cockpit"]
        UI["Cockpit DGE-IF<br/>localhost:4175"] --> RN["docs/raw_notes/<br/>Pedido de Negócio"]
    end

    subgraph L2["Layer 2 • Intenção & Orquestração"]
        RN --> IW["/intentwise<br/>Contrato drafts/ → ready/"]
        IW --> G1{{"Gate 1<br/>Demand Brief + Gaps"}}
        G1 -->|Aprovo| G2{{"Gate 2<br/>Graph Brief (Nós + Provas)"}}
    end

    subgraph L3["Layer 3 • Memória & Especialistas"]
        WL["Whyloom<br/>context · impact · DEC-0001"] -. "restrições vigentes" .-> IW
        WL -. "raio de impacto" .-> G2
        UT["/ultrathink<br/>Trade-offs & ADR"] -.-> G2
        AG["databricks-specialist<br/>+ Copilot/Codex"]
    end

    subgraph L4["Layer 4 • Engenharia Databricks & Power BI-as-Code"]
        G2 -->|Aprovo| AG
        AG --> DAB["databricks.yml + resources/<br/>Serverless SDP + UC Metric View (YAML 1.1)"]
        DAB --> MED["Medallion Pipeline (L3 Cloud)<br/>Bronze → Silver (PII SHA-256) → Gold"]
        MED --> PBI["Power BI-as-Code (PBIP/TMDL/PBIR 2.15)<br/>KPIs + Slicers + Gráficos + Tooltips → App/Web"]
    end

    subgraph L5["Layer 5 • Provas Físicas, Regressão BI, Docker QA, DevOps & FinOps"]
        PBI --> PRV["Provas L1–L3 + Regressão Power BI R1–R6<br/>DABs Strict · Pytest · Parity 30/30 · Docker QA (8/8)"]
        PRV -->|100% PASS| CI["DevOps CI/CD (Verde)<br/>azure-pipelines.yml (WIF) / GitHub Actions<br/>+ Azure Boards Sync (ado.json)"]
        CI --> FIN["FinOps Monitoring<br/>system.billing.usage + Token Budget"]
        CI --> REV["/dge-review + /dge-compound<br/>whyloom accept + secrets-scanner"]
        REV --> BS["Brief-Spec<br/>Outcome Brief + PDF/Teams/Slack"]
        REV --> AF["Archflow + archive-delivery.sh<br/>docs/architecture/vYYYY-MM-DD-DEM-id/"]
        AF -. "projeção visual ao vivo" .-> UI
    end
```

---

## 3. Como as Funcionalidades Estão Divididas pelos Layers (5 Camadas)

| Layer | Papel Arquitetural | Módulos Pertencentes | Caminhos no Repositório |
| :--- | :--- | :--- | :--- |
| **Layer 1 — Interface & Handoff** | Conduzir visualmente a análise, apresentar resultados e notificar stakeholders com previsibilidade. | Cockpit DGE-IF (React+Vite+Node), Brief-Spec (`Outcome Brief`, `Checkpoints`, `notify`), Archflow HTML | `apps/cockpit/`, `docs/architecture/`, `delivery-graph/reports/` |
| **Layer 2 — Governança & Orquestração** | Controlar fronteira de decisão humana e máquina de estados do grafo com provas obrigatórias. | Intentwise (`validate_contract.py`), Delivery Graph (`dge` CLI, 10 `/dge-*` skills, `graph.json`, ADO/Linear dry-run) | `.intentwise/`, `delivery-graph/graph.json`, `delivery-graph/demands/`, `delivery-graph/sync/` |
| **Layer 3 — Agentes, Skills & Memória** | Injetar conhecimento técnico Databricks, memória arquitetural determinística e deliberação estruturada. | Whyloom, `databricks-specialist`, Copilot Collection (`/ultrathink`, `/code-review`, `/simplify`), Understand-Anything (opt) | `.whyloom/`, `whyloom.yaml`, `.github/agents/`, `.github/skills/`, `.github/instructions/`, `.agents/skills/` |
| **Layer 4 — Engenharia Databricks** | Definir infraestrutura declarativa Serverless, pipelines Medallion, jobs e contratos de dados YAML. | Databricks DABs, Spark Declarative Pipelines (`pyspark.pipelines`), Unity Catalog, transformações puras | `databricks.yml`, `resources/*.yml`, `src/databricks_factory/` |
| **Layer 5 — Provas, DevOps, FinOps & Segurança** | Provar qualidade L1–L3, automatizar CI/CD (**Azure DevOps** / GitHub Actions), controlar custos DBU + tokens LLM (**FinOps**) e barrar segredos. | `pytest`, `dq_runner.py`, `finops_gate.py`, `billing_queries.sql`, `azure-pipelines.yml`, `ci-dge-if.yml`, `azure-devops-specialist`, `databricks-finops-specialist`, `secrets-scanner`, `AgentDash` | `tests/`, `delivery-graph/demands/*/evidence/`, `src/databricks_factory/finops/`, `azure-pipelines.yml`, `.github/workflows/`, `.github/hooks/` |

---

## 4. Como os Módulos se Conversam (Entrada → Saída / I/O)

Toda comunicação entre módulos acontece por **artefatos versionados no Git ou contratos JSON determinísticos** (sem banco paralelo):

| Fluxo | Módulo Origem | Saída (Output) | Módulo Destino | Entrada Consumida (Input) |
| :-: | :--- | :--- | :--- | :--- |
| **1** | **Cockpit / Negócio** | `docs/raw_notes/DEM-<id>-*.md` | **Whyloom + Intentwise** | Texto bruto de requisitos + escopo inicial de negócio. |
| **2** | **Whyloom** | `context` + `impact` (arquivos, símbolos e decisões `DEC-*`) | **Intentwise + `/ultrathink` + Agente** | Restrições arquiteturais vigentes e raio de impacto antes de alterar código. |
| **3** | **Intentwise** | `.intentwise/ready/IW-<id>-*.md` (`validate_contract.py` = `VALID`) | **Delivery Graph (`/dge-deliver`)** | Critérios `AC01..ACN`, decisões `D001..DN` e níveis de prova `L1–L3`. |
| **4** | **Delivery Graph** | `delivery-graph/graph.json` (`dge next` → nó `ready` + `REQ-*`) | **`databricks-specialist`** | Escopo fechado do nó + `.github/instructions/*.instructions.md`. |
| **5** | **Databricks Medallion** | `databricks.yml`, `resources/*.yml`, `orders_sdp.py`, `orders_medallion.py`, `orders_contract.yaml` | **Motor de Provas (`dge evidence run`)** | Alvos de execução para `bundle validate --strict`, `pytest` e `dq_runner.py`. |
| **6** | **Motor de Provas** | `evidence/NODE-<id>/` (`evidence.json`, `verification.md`, `EVD-*.json`) | **Delivery Graph (`dge done`) + `/dge-review`** | Comprovação física exigida pelo motor para liberar transição `verified → done`. |
| **7** | **DGE + Whyloom** | `review-*.md`, `learnings/*.md`, `sync/ado.json`, `.whyloom/decisions/DEC-*.md` | **Brief-Spec + Azure DevOps** | Provas `[direct/pass]` para o `Outcome Brief` e payload de sincronização de Work Items. |
| **8** | **Archflow + Archive** | `docs/architecture/vYYYY-MM-DD-DEM-<id>/` (walkthrough, status, whyloom-map) | **Cockpit DGE-IF + Git** | Visualização unificada nas abas do Cockpit + histórico imutável no repositório. |
| **9** | **DevOps (`azure-pipelines.yml` / `ci-dge-if.yml`)** | Execução CI/CD (L1 DABs, L2 Pytest/DQ, FinOps Gate, Secrets, `ado.json`) + Deploy Prod com aprovação | **Azure Boards / Repos / Databricks Prod** | Bloqueia PRs fora de padrão, sincroniza Work Items (`/azure-devops-task`) e promove bundles via WIF/OAuth M2M. |
| **10** | **FinOps (`finops_gate.py` + `billing_queries.sql`)** | Relatório JSON de guardrails (`finops_budget.yaml`) + SQL `system.billing.usage` | **CI/CD Gate + Databricks AI/BI Alerts** | Barra clusters classic/continuous indevidos antes do deploy e monitora DBU/USD por `cost_center` e orçamento de tokens por demanda. |

*(Detalhamento completo em [docs/ARCHITECTURE-LAYERS-IO.md](docs/ARCHITECTURE-LAYERS-IO.md).)*

---

## 5. Tabela Completa de Funcionalidades — Para que Serve, Impacto e Resultado Esperado

| Layer | Funcionalidade / Módulo | Para que serve | Qual o impacto | Resultado esperado | Status v1.0 |
| :--- | :--- | :--- | :--- | :--- | :---: |
| **L1** | **Cockpit DGE-IF (`apps/cockpit/`)** | Conduzir visualmente as 4 Fases, **Onboarding Brownfield**, **Histórico & Vínculo Azure DevOps**, **Status Semanal** e visuais HTML em `localhost:4175`. | Elimina atrito de terminal para analistas/gestores mantendo 100% do estado no Git. | Esteira visual completa + abas *Histórico & ADO*, *Status Semanal* e *Visuais Unificados*. | ✅ Validado |
| **L1** | **Status Semanal Automático (`scripts/generate-weekly-status.py`)** | Consolidar Git + DGE + Intentwise + Whyloom + FinOps + ADO em **Slides Executivos HTML (Gestão)** + **Relatório Técnico (Brief-Spec Orient)**. | Elimina montagem manual de status semanal e garante métricas 100% ancoradas em provas físicas. | `docs/reports/weekly/YYYY-Www/weekly-executive-slides.html` e `weekly-technical-status.md` em 1 clique. | ✅ Validado |
| **L2** | **Vínculo Bidirecional Azure DevOps (`scripts/ado-link-sync.py` + `dge sync ado` + `/azure-devops-task`)** | Vincular nós DGE a um `Parent PBI ID` e a `ado_task_id` reais (via UI, MCP ou REST/WIF) alternando automaticamente para `update` sem duplicar cards. | Conecta o grafo técnico do Git aos boards corporativos do Azure DevOps sem perder autoridade única. | `delivery-graph/sync/ado.json` + `graph.json` sincronizados com IDs reais e testados (`pytest`). | ✅ Validado |
| **L3** | **Onboarding Brownfield & Loop de Aprendizado (`onboard-existing.sh`, `compound-and-refresh.sh`, `dge learnings --about`)** | Mapear repos legados sem LLM na 1ª passada e retroalimentar novas demandas e o grafo Whyloom com lições anteriores. | Acelera entrada em projetos existentes e impede repetir erros já corrigidos (ex.: DABs `--strict`). | `npx dge learnings --about "databricks dabs"` retorna lições com tags e atualiza grafo/mapa. | ✅ Validado |
| **L1** | **Brief-Spec (`0.6.0`) — `Outcome Brief` & `notify`** | Padronizar fechamento em 7 campos (`DONE` exige `[direct/pass]`), exportar HTML/PDF/MP3 e alertar Slack/Teams. | Acaba com relatórios vagos/alucinados e reduz tempo de leitura executiva para ~30s. | `DEM-001-outcome-brief.md` validado (`VALID`) + `brief-spec doctor` 8/8 PASS. | ✅ Validado *(alertas: ⚙️)* |
| **L1** | **Archflow (4 modos + Guard anti-sobrescrita `validate-archflow-versioning.py` + `archive-delivery.sh`)** | Gerar slides, diagramas animados e walkthrough Medallion, **bloqueando sobrescrita acidental de `architecture-diagram.html`** até que seja versionado (com sufixo `-r2/-r3` se já existir). | Documentação arquitetural nunca se perde nem sobrescreve entregas anteriores. | `validate-archflow-versioning.py` (`pytest` 2/2) + alerta visual no Cockpit + snapshots em `docs/architecture/vYYYY-MM-DD-DEM-<id>/`. | ✅ Validado |
| **L2** | **Intentwise (`intentwise/v0.4` + `validate_contract.py`)** | Transformar pedido bruto em contrato com fronteira de decisão e critérios L1–L3 antes de codar. | Evita construir o pipeline errado por requisito ambíguo ou falta de regra de PII/SLA. | `.intentwise/completed/IW-001-medallion-orders.md` passando `validate_contract.py`. | ✅ Validado |
| **L2** | **Delivery Graph (`/dge-deliver`, Gates 1–2, `dge done`)** | Orquestrar demandas → requisitos → trilhas → nós bloqueando `done` sem evidência física gravada. | Remove o viés de agentes "auto-declararem sucesso" e organiza entregas complexas. | `DEM-001` com **4/4 nós `done`**, 0 bloqueios e `npx dge validate` verde. | ✅ Validado |
| **L2** | **DGE Review, Compound & ADO/Linear Sync** | Auditar riscos da demanda, registrar lições reutilizáveis e gerar payload *dry-run* para Azure Boards/Linear. | Erros resolvidos (ex.: DABs `--strict`) viram regra permanente; rastreabilidade corporativa pronta. | `review-DEM-001.md`, `learnings/dabs-strict-*.md` e `sync/ado.json` gerados. | ✅ Validado |
| **L3** | **Whyloom (`0.8.0` + Git Hooks)** | Indexar deterministicamente código/DABs/contratos, calcular `impact`/`context` e governar decisões `DEC-*`. | Reduz regressões em pipelines downstream e preserva o *porquê* de cada regra de negócio. | `DEC-0001` aceito (`whyloom validate` OK), índice automático em todo commit e mapa HTML. | ✅ Validado |
| **L3** | **`databricks-specialist` + Instructions (`databricks`, `sql`, `data-contracts`, `python`)** | Aplicar automaticamente padrões Databricks Serverless, DABs, SDP, Liquid Clustering e SQL limpo. | Eleva consistência técnica dos pipelines gerados por qualquer agente (Copilot/Codex). | Código sem catálogos/segredos hardcoded e aderente ao validador `--strict`. | ✅ Validado |
| **L3** | **Engenharia Copilot Collection (`/ultrathink`, `/code-review`, `/simplify`, `/adr-write`)** | Apoiar decisões complexas (matriz de trade-offs), revisar PRs em 8 categorias e evitar código duplicado. | Melhora qualidade arquitetural e reduz dívida técnica antes do merge. | Trade-offs auditáveis e revisões estruturadas disponíveis via slash commands. | ✅ Validado |
| **L3** | **Understand-Anything *(Opcional)*** | Gerar grafo educativo com tours guiados e visão de domínios de negócio para PMs e onboarding Brownfield. | Acelera entendimento de repositórios legados Databricks sem depender só de engenheiros seniores. | Guia e `.gitignore` prontos em [docs/UNDERSTAND_ANYTHING.md](docs/UNDERSTAND_ANYTHING.md). | 🔌 Opcional |
| **L4** | **Databricks DABs Serverless (`databricks.yml` + `resources/*.yml`)** | Declarar pipelines SDP e Jobs Serverless parametrizados por ambiente (`dev`/`prod`) no Unity Catalog. | Deploy reproduzível, governado no Git e sem configuração manual clicada em UI. | `databricks bundle validate --strict --target dev` → **`Validation OK!`** em `dbx-workshop`. | ✅ Validado |
| **L4** | **Medallion Bronze→Silver→Gold (`orders_sdp.py`, `orders_medallion.py`, `orders_contract.yaml`)** | Ingerir JSON via Auto Loader, deduplicar por `updated_at`, aplicar SHA-256 em PII e agregar receita Gold. | Separa lógica testável (L2 em milissegundos) da execução em nuvem (L3 Serverless). | Transformações idempotentes, PII mascarado e contrato YAML versionado. | ✅ Validado |
| **L5** | **Provas L2 (`pytest` + `dq_runner.py`)** | Provar regras de negócio, quarentena `<= 5%`, zero PII e reconciliação financeira `Silver == Gold`. | Garante integridade dos números antes de qualquer execução ou publicação em workspace. | `pytest` **4/4 passed** + `dq_runner.py` **`passed: true`** (`330.0 == 330.0`). | ✅ Validado |
| **L5** | **DevOps — Azure DevOps (`azure-pipelines.yml`, `azure-devops-specialist`, `/azure-devops-task`, `dge sync ado`) + GitHub Actions** | Integrar CI/CD multi-stage com WIF (sem PATs), ingestão de Work Items no Intentwise, sincronização de Tasks no Azure Boards e validação automática em PR. | Permite rodar a fábrica no ecossistema corporativo **Azure DevOps** ou **GitHub**, com aprovação manual antes de Prod. | `azure-pipelines.yml` + `ci-dge-if.yml` + `delivery-graph/sync/ado.json` + botão **Azure DevOps Sync** no Cockpit. | ✅ Ativo *(creds CI: ⚙️)* |
| **L5** | **FinOps — Databricks Cloud + Agêntico (`finops_gate.py`, `finops_budget.yaml`, `billing_queries.sql`, `databricks-finops-specialist`)** | Aplicar guardrails de custo DBU (Serverless obrigatório, sem `continuous: true` em dev, tags `cost_center`, `system.billing.usage`) e teto de tokens LLM por demanda. | Evita explosão de custo em nuvem (clusters ociosos) e desperdício de tokens de IA via `whyloom context --compact` + roteamento por risco. | `finops_gate.py` **`passed: true`** (5/5 `pytest`), SQL de chargeback pronto e botão **Rodar FinOps Gate** no Cockpit. | ✅ Validado |
| **L1** | **Inventário Incremental de Arquivos Brutos (`scripts/intake-inventory.py`)** | Escanear `docs/raw_notes/**` (com subpastas) por SHA-256 sem LLM, enviando ao `/intentwise` apenas `NEW`/`MODIFIED` e rastreando contratos impactados. | Elimina releitura repetida (FinOps de tokens) e *context rot* em projetos com muitas atas/specs. | `.intake-inventory.json` + painel na Fase 1 do Cockpit + `pytest` PASS. | ✅ Validado |
| **L4/L5** | **Power BI-as-Code & `.pbit` Studio (`pbi-pbit-studio.py`, `pbi-tmdl-gate.py`, `pbi-add-measure.py`, `pbi-to-html.py`, `/powerbi-to-webapp`, `powerbi-modeling-mcp`)** | Ler/auditar `.pbit` (modo `--anonymize`), adicionar medidas DAX + `cardVisual` PBIR `2.15.0` sem abrir PBI Desktop (limpando `SecurityBindings`), converter `.pbit → PBIP` oficial e migrar para HTML/Databricks Metric Views. | Permite governar, evoluir ou migrar Power BI 100% via código Python no Git — usuário final só abre no Desktop ou Power BI Web. | `bi/orders_executive/` (PBIR `2.15.0`) + `pbi-pbit-studio.py` + `pytest` PASS. | ✅ Validado |
| **L4/L1** | **DEM-002 — Unity Catalog Metric View (YAML 1.1) + Databricks App React (`apps/orders_bi_app/`)** | Centralizar as 6 métricas DAX do Power BI em `orders_executive.metric_view.sql` (via DABs `sql_task`), provar paridade `0.00%` (`metric_parity.py`) e servir App React com `config/metric-views/definitions.json` (`executor: "user"` OBO), estados loading/empty/error e linhagem DAX→SQL. | Fecha o ciclo completo de migração Power BI → Databricks Lakehouse + App Web com governança Unity Catalog. | `8/8 nós done` (`DEM-001` + `DEM-002`), `30/30` paridade `0.00%`, `DABs --strict` OK e App ao vivo (`localhost:4180`). | ✅ Validado |
| **L5** | **Segurança & Paralelismo (`secrets-scanner`, `kb-staleness-warning`, `AgentDash`)** | Bloquear segredos hardcoded, alertar KBs > 90 dias e detectar colisões entre agentes em `git worktrees`. | Mitiga vazamento de credenciais, código obsoleto e conflitos de merge em paralelo. | `secrets-scanner` 0 achados; alerta de KBs auditado em `RELEASE-v1.0-AUDIT.md`. | ✅ Ativo *(AgentDash: 🔌)* |

---

## 6. Fechamento da Versão v1.0.0 — Auditoria, Correções & Evidências

O relatório completo de fechamento (todos os 10 grupos de testes, os **6 problemas reais encontrados e corrigidos no framework/harness** — incluindo a correção do warning depreciado `development: true` no Databricks DABs `--strict` — e o backlog pós-v1.0) está documentado em:

* **[docs/RELEASE-v1.0-AUDIT.md](docs/RELEASE-v1.0-AUDIT.md)** — Relatório de Fechamento v1.0.0
* **[docs/ARCHITECTURE-LAYERS-IO.md](docs/ARCHITECTURE-LAYERS-IO.md)** — Camadas & Contratos de Entrada/Saída entre Módulos
* **[delivery-graph/reports/DEM-001-outcome-brief.md](delivery-graph/reports/DEM-001-outcome-brief.md)** — Outcome Brief Validado do Piloto `DEM-001`
* **[docs/architecture/v2026-12-22-DEM-001/](docs/architecture/v2026-12-22-DEM-001/)** — Snapshot Imutável da Entrega `DEM-001`

---

## 7. Apresentações Executivas & Início Rápido

### Apresentações Interativas (`docs/architecture/`)
* [01-fluxo-entrega-dge-if.html](docs/architecture/01-fluxo-entrega-dge-if.html) — Fluxo Executivo DGE-IF (4 Fases animadas)
* [03-funcionamento-fabrica-agentica-databricks.html](docs/architecture/03-funcionamento-fabrica-agentica-databricks.html) — Funcionamento na Prática (**com Slide 2 sem tecniquês** + walkthrough Medallion)

### Comandos Principais
```bash
# 1. Ativar ambiente Python local
source .venv/bin/activate

# 2. Rodar a suíte completa de provas (L1 + L2 + Governança)
databricks bundle validate --strict --target dev
npx dge validate
whyloom doctor
pytest -v
python src/databricks_factory/quality/dq_runner.py \
  --contract src/databricks_factory/contracts/orders_contract.yaml

# 3. Subir o Cockpit DGE-IF ao vivo (http://127.0.0.1:4175)
npm run cockpit:dev
```

---

## 8. Especificação Formal da Fábrica (Para Replicar, Alterar & Estudar)

Qualquer pessoa ou agente de IA pode **estudar, replicar do zero ou adaptar** esta fábrica (inclusive para outras plataformas de dados ou trackers) usando a suíte formal em `docs/spec/` (validada automaticamente via `.venv/bin/python scripts/validate-factory-spec.py` e `pytest`):

* **[docs/spec/FACTORY_SPEC.md](docs/spec/FACTORY_SPEC.md)** — Especificação normativa (padrão RFC 2119: `MUST`/`SHOULD`/`MAY`), invariantes, ciclo de vida em 5 fases, Gates e glossário.
* **[docs/spec/factory-blueprint.yaml](docs/spec/factory-blueprint.yaml)** — Manifesto declarativo *machine-readable* com camadas, módulos, gates, scripts e pontos de extensão.
* **[docs/spec/REPLICATION_GUIDE.md](docs/spec/REPLICATION_GUIDE.md)** — Guia prático para clonar, limpar o piloto `DEM-001`, parametrizar Databricks/FinOps e trocar de nuvem ou tracker.
* **[docs/spec/STUDY_PATH.md](docs/spec/STUDY_PATH.md)** — Trilha de estudo guiada em 60 minutos por perfil (Gestão/Negócio, Engenharia de Dados e Arquitetura/Platform/DevOps).
* **[docs/OPERATIONAL_RUNBOOK.md](docs/OPERATIONAL_RUNBOOK.md)** — Runbook operacional de 1 página (fluxo diário, comandos Power BI-as-Code e troubleshooting de gates).

---

## 9. Regra de Sobrescrita & Versionamento do Archflow (Validada Automaticamente)

Os 4 comandos do Archflow (`/archflow`, `/archflow-slides`, `/archflow-diagram`, `/archflow-walkthrough`) gravam sempre em `architecture-diagram.html` na raiz. Para **nunca perder uma versão anterior**:

1. **Validador automático:** `.venv/bin/python scripts/validate-archflow-versioning.py` compara o SHA-256 de `architecture-diagram.html` contra `docs/architecture/v*/` e bloqueia (`exit 1` / alerta no Cockpit) se houver arquivo não versionado na raiz.
2. **Arquivamento seguro sem sobrescrita:** `./scripts/archive-delivery.sh DEM-<id> [slides|report|walkthrough|diagram]` salva com sufixo automático `-r2`/`-r3` caso já exista arquivo para o mesmo modo na data e limpa o rascunho da raiz após confirmar a cópia.

---

## 10. Licença, Créditos & Bibliografia

Este repositório é licenciado sob **[MIT License](LICENSE)** (compatível com todos os projetos open-source integrados). Todos os créditos dos frameworks, skills e metodologias originais pertencem aos seus respectivos autores — ver lista completa em **[CREDITS.md](CREDITS.md)**:

* **Rafael Oliveira (`rafaelolsr`):** [delivery-graph](https://github.com/rafaelolsr/delivery-graph), [intentwise](https://github.com/rafaelolsr/intentwise), [whyloom](https://github.com/rafaelolsr/whyloom), [copilot-collection](https://github.com/rafaelolsr/copilot-collection), [archflow](https://github.com/rafaelolsr/archflow), [agentdash](https://github.com/rafaelolsr/agentdash) e [skills-getting-started-with-github-copilot](https://github.com/rafaelolsr/skills-getting-started-with-github-copilot).
* **Luan Moreno M. Maciel (`luanmorenommaciel`):** [brief-spec](https://github.com/luanmorenommaciel/brief-spec) e [seamwise](https://github.com/luanmorenommaciel/seamwise).
* **Augusto Cezar (`gustocezar`):** [converge](https://github.com/gustocezar/converge) e [task-spec](https://github.com/gustocezar/task-spec).
* **KnowifyLab (`Yuxiang Lin / Infinite Universe, Inc.`):** [Understand-Anything](https://github.com/KnowifyLab/Understand-Anything).
* **Databricks Docs:** [DABs](https://docs.databricks.com/dev-tools/bundles/), [Spark Declarative Pipelines](https://docs.databricks.com/aws/en/dlt/) e [System Tables Billing/FinOps](https://docs.databricks.com/aws/en/admin/system-tables/billing).

