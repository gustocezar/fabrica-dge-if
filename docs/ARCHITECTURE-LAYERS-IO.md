# Arquitetura em Camadas (Layers) & Contratos de Entrada/Saída (I/O) entre Módulos

Este documento detalha **como as funcionalidades da Fábrica Agêntica DGE-IF (Databricks) estão divididas por camadas** e **qual é a entrada e saída exata** que conecta cada módulo ao próximo — garantindo **autoridade única** e **zero banco de dados paralelo**.

---

## 1. Divisão das Funcionalidades pelos 5 Layers Arquiteturais

```mermaid
flowchart TB
    L1["LAYER 1 — Experiência Humana & Handoff<br/>Cockpit DGE-IF (React+Vite+Node) • Brief-Spec (Outcome Brief / PDF / Slack / Teams) • Apresentações HTML"]
    L2["LAYER 2 — Governança de Intenção & Orquestração<br/>Intentwise (Contratos L1–L3) • Delivery Graph (graph.json, Gates 1 e 2, fila sequencial, ADO/Linear sync)"]
    L3["LAYER 3 — Inteligência, Especialistas & Memória Viva<br/>Copilot CLI / Codex / Antigravity • databricks-specialist • /ultrathink • Whyloom (grafo determinístico) • Understand-Anything (opt)"]
    L4["LAYER 4 — Engenharia de Dados Databricks (Execução)<br/>DABs (databricks.yml + resources/*.yml) • Serverless SDP (Bronze→Silver→Gold) • Contratos YAML • Transformações Puras"]
    L5["LAYER 5 — Provas Físicas, Segurança & Observabilidade<br/>pytest (L2) • dq_runner.py (reconciliação & PII) • DABs --strict (L1) • secrets-scanner • kb-staleness • Archflow • AgentDash"]

    L1 --> L2
    L2 --> L3
    L3 --> L4
    L4 --> L5
    L5 -. "evidências & memória retornam ao Git" .-> L1
```

| Layer | Responsabilidade Central | Módulos / Ferramentas | Diretórios no Repositório |
| :--- | :--- | :--- | :--- |
| **Layer 1 — Interface & Handoff** | Conduzir a análise visualmente, apresentar arquitetura e comunicar resultados/decisões a stakeholders sem tecniquês. | Cockpit DGE-IF, Brief-Spec (`Outcome Brief`, `Checkpoints`, `notify`), Archflow HTML | `apps/cockpit/`, `docs/architecture/`, `delivery-graph/reports/*-outcome-brief.md` |
| **Layer 2 — Governança & Orquestração** | Transformar pedidos brutos em contratos aprovados e controlar a máquina de estados dos nós com 2 Gates humanos. | Intentwise (`validate_contract.py`), Delivery Graph (`dge` CLI + 10 `/dge-*` skills) | `.intentwise/`, `delivery-graph/graph.json`, `delivery-graph/demands/`, `delivery-graph/sync/` |
| **Layer 3 — Agentes & Memória** | Fornecer contexto estrutural determinístico, decisões históricas, deliberação técnica e padrões Databricks aos agentes. | Whyloom, Copilot Collection (`/ultrathink`, `/code-review`, `/simplify`), `databricks-specialist`, Understand-Anything (opt) | `.whyloom/`, `whyloom.yaml`, `.github/agents/`, `.github/skills/`, `.github/instructions/`, `.agents/skills/` |
| **Layer 4 — Plataforma Databricks** | Materializar infraestrutura declarativa, pipelines Medallion Serverless, jobs de qualidade e contratos de dados. | Databricks CLI (DABs), Spark Declarative Pipelines (`pyspark.pipelines`), Unity Catalog, YAML Data Contracts | `databricks.yml`, `resources/*.yml`, `src/databricks_factory/` |
| **Layer 5 — Provas, DevOps, FinOps & Segurança** | Provar fisicamente L1–L3, automatizar CI/CD (**Azure DevOps** / GitHub Actions), governar custos DBU + tokens LLM (**FinOps**) e impedir vazamento de segredos. | `pytest`, `dq_runner.py`, `finops_gate.py`, `billing_queries.sql`, `azure-pipelines.yml`, `ci-dge-if.yml`, `azure-devops-specialist`, `databricks-finops-specialist`, `secrets-scanner`, `AgentDash` | `tests/`, `delivery-graph/demands/*/evidence/`, `src/databricks_factory/finops/`, `azure-pipelines.yml`, `.github/workflows/`, `.github/hooks/` |

---

## 2. Como os Módulos se Conversam (Matriz Completa de Entrada → Saída)

Todo acoplamento entre módulos acontece exclusivamente por **artefatos versionados no Git ou saídas JSON/CLI determinísticas** — nunca por estado oculto em memória:

| # | Módulo Origem | Saída Produzida (Artefato / Contrato) | Módulo Destino | Como o Destino Consome a Entrada |
| :-: | :--- | :--- | :--- | :--- |
| **1** | **Negócio / Cockpit (Intake)** | `docs/raw_notes/DEM-<id>-*.md` | **Whyloom + Intentwise** | `whyloom context` identifica arquivos afetados; `/intentwise` lê a nota bruta e extrai requisitos e ambiguidades. |
| **2** | **Whyloom (Memória)** | JSON/texto de `whyloom context` e `whyloom impact` (arquivos, símbolos e decisões `DEC-*` vigentes) | **Intentwise + `/ultrathink` + Agente** | Alimenta restrições arquiteturais vigentes antes de desenhar o contrato ou editar qualquer arquivo. |
| **3** | **Intentwise (Contrato)** | `.intentwise/ready/IW-<id>-*.md` validado por `validate_contract.py` (`Disposition: DEFERRED`) | **Delivery Graph (`/dge-deliver`)** | O maestro DGE converte critérios `AC01..ACN` e decisões `D001..DN` em `DEM`, `REQ`, `GAP` e `NODE` no `graph.json`. |
| **4** | **`/ultrathink` (Deliberação)** | Matriz de trade-offs + ADR candidato (ex.: Serverless SDP vs Job) | **Delivery Graph (Gate 2) + Whyloom** | Refina os nós técnicos do grafo e vira decisão canônica em `.whyloom/decisions/DEC-*.md`. |
| **5** | **Delivery Graph (`dge next`)** | Próximo nó `ready` + requisitos `REQ-*` + contrato de validação | **`databricks-specialist` (Copilot/Codex)** | O agente implementa apenas o escopo daquele nó seguindo `.github/instructions/*.instructions.md`. |
| **6** | **Databricks Medallion + DABs** | `databricks.yml`, `resources/*.yml`, `orders_sdp.py`, `orders_medallion.py`, `orders_contract.yaml` | **Provas L1–L3 (`dge evidence run`)** | `bundle validate --strict` (L1), `pytest` (L2) e `dq_runner.py` (L2/L3) executam diretamente sobre esses arquivos. |
| **7** | **Motor de Provas (`dge evidence run`)** | `delivery-graph/demands/DEM-<id>/evidence/NODE-<id>/` (`evidence.json`, `verification.md`, `EVD-*.json`) | **Delivery Graph (`dge done`) + `/dge-review`** | O motor só libera a transição `verified → done` quando `evidence.json` comprova saída exit 0 satisfazendo o contrato. |
| **8** | **Delivery Graph (`graph.json`)** | `delivery-graph/sync/ado.json`, `reports/review-*.md`, `learnings/*.md`, `view/index.html` | **Azure DevOps + Whyloom + Brief-Spec + Cockpit** | ADO sincroniza Work Items; Whyloom registra o *porquê* (`reflect`/`accept`); Brief-Spec cita provas `[direct/pass]`. |
| **9** | **Brief-Spec (`validate outcome`)** | `delivery-graph/reports/DEM-<id>-outcome-brief.md` validado (`Status: DONE/REVIEW/DECIDE`) | **Stakeholders (Slack / Teams / PDF / MP3)** | `brief-spec notify` / `export` entrega comunicação padronizada, checada contra segredos e frescor do `git HEAD`. |
| **10** | **Archflow + `archive-delivery.sh`** | `docs/architecture/vYYYY-MM-DD-DEM-<id>/` (`walkthrough.html`, `graph-status.md`, `whyloom-map.html`) | **Cockpit DGE-IF + Git** | O Cockpit renderiza os 3 HTMLs nas abas unificadas e o Git guarda o snapshot imutável da entrega. |
| **11** | **Hooks & Observabilidade** | Alertas de `secrets-scanner`, `kb-staleness-warning` e mapa de colisões `AgentDash` | **Operador Humano / CI** | Bloqueiam vazamento de segredos, avisam sobre KBs antigos (>90d) e previnem conflitos de merge em worktrees paralelos. |
| **12** | **DevOps (`azure-pipelines.yml` / `ci-dge-if.yml`)** | Stages de validação (DGE, Pytest, DQ, FinOps, DABs `--strict`) + Deploy Prod com aprovação | **Azure DevOps / GitHub / Databricks** | Garante promoção auditável sem PATs (via WIF / OAuth M2M) e rastreabilidade bidirecional com Azure Boards (`/azure-devops-task` + `ado.json`). |
| **13** | **FinOps (`finops_gate.py` + `billing_queries.sql`)** | Veredito JSON contra `finops_budget.yaml` + query `system.billing.usage` | **CI/CD Gate + Cockpit + AI/BI Alerts** | Bloqueia pipelines `continuous` em dev ou classic sem justificativa e mede custo real (DBU/USD + teto de tokens por demanda). |
