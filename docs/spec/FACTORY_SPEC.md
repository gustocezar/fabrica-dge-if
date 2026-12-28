# Especificação Formal da Fábrica Agêntica DGE-IF (`FACTORY_SPEC`)

- **Identificador da Fábrica:** `fabrica-dge-if`
- **Versão da Spec:** `5.3.0`
- **Domínio de Referência:** Engenharia de Dados em Databricks (Serverless DABs + Spark Declarative Pipelines + Unity Catalog + Medallion)
- **Licença:** MIT (`LICENSE`)
- **Blueprint Machine-Readable:** [`factory-blueprint.yaml`](factory-blueprint.yaml)

> **Convenção Normativa (RFC 2119):** As palavras **MUST** (obrigatório), **MUST NOT** (proibido), **SHOULD** (recomendado) e **MAY** (opcional) nesta especificação definem requisitos verificáveis para qualquer replicação, alteração ou auditoria desta fábrica.

---

## 1. Propósito e Filosofia Arquitetural

A **Fábrica Agêntica DGE-IF** (*Delivery Graph Engine + Intentwise Framework*) padroniza a entrega de projetos de dados conduzidos por agentes de IA sob governança humana explícita. Ela foi projetada para resolver cinco falhas crônicas de times que adotam IA sem método:

1. **Ambiguidade de escopo:** agentes começam a codar sem contrato aprovado (`Intentwise` fecha a fronteira antes do código).
2. **Amnésia arquitetural:** agentes quebram pipelines downstream ou desfazem decisões antigas (`Whyloom` injeta contexto determinístico e decisões `DEC-*`).
3. **Auto-declaração de sucesso:** agentes marcam tarefas como prontas sem prova executável (`Delivery Graph` bloqueia `done` sem evidência física no disco).
4. **Explosão de custo e risco operacional:** pipelines sobem em clusters caros ou vazam segredos (`FinOps Gate` + `secrets-scanner` + `DABs --strict`).
5. **Perda de documentação e governança:** diagramas sobrescrevem uns aos outros e relatórios semanais são montados manualmente (`Archflow Guard` + `Brief-Spec` + `generate-weekly-status.py`).

### Invariantes Fundamentais (MUST)

- **INV-01 — Autoridade Única no Git:** Todo estado canônico da fábrica (contratos, grafo de entrega, evidências físicas, decisões arquiteturais, relatórios e snapshots visuais) **MUST** residir em arquivos versionados no Git. A fábrica **MUST NOT** depender de banco de dados paralelo proprietário para estado de governança.
- **INV-02 — Intenção Antes de Código (Exigida no CI):** Nenhuma implementação em `src/`, `resources/`, `apps/` ou `ontology/` **MUST** avançar no CI sem demanda `DEM-###` + contrato validado em `.intentwise/` ou exceção auditável `FLOW-WAIVER:` (`scripts/validate-factory-flow-gate.py`).
- **INV-03 — Prova Física Obrigatória e Auditada:** Nenhum nó do grafo (`delivery-graph/graph.json`) **MUST** transicionar para `done` sem evidência gravada em `delivery-graph/demands/<DEM-ID>/evidence/<NODE-ID>/`, auditada quanto à correspondência de comando (proibindo `echo ok`/no-ops) e reexecutada no CI via `scripts/validate-dge-evidences.py --rerun`.
- **INV-04 — Serverless-First, FinOps & Alertas Governados:** Todo bundle Databricks **MUST** passar no `finops_gate.py` (4 tags obrigatórias em todos os recursos, sem `continuous: true` em `dev`), no `billing_usage_check.py` (`usage_unit='DBU'`, falha em `ALERT`/`NO_DATA`), exigir `alert_email` real via variável de deploy (bloqueando `example.com` em `hml`/`prod` via `scripts/resolve-target-config.py`) e passar em `databricks bundle validate --strict`.
- **INV-05 — Proteção Anti-Sobrescrita do Archflow:** Todo comando `/archflow*` sobrescreve `architecture-diagram.html` na raiz. Antes de gerar novo artefato visual ou encerrar entrega, o operador/CI **MUST** validar com `scripts/validate-archflow-versioning.py` e arquivar em `docs/architecture/vYYYY-MM-DD-<DEM-ID>/` via `scripts/archive-delivery.sh`.
- **INV-06 — Separação entre Lógica Pura (L2) e Runtime Cloud (L3):** Regras de transformação Medallion, mascaramento PII e reconciliação **MUST** ser isoladas em funções puras testáveis localmente em milissegundos (`pytest` + `dq_runner.py`) antes de subir ao workspace Databricks.
- **INV-07 — Aprendizado Contínuo Retroalimentado:** Ao final de cada demanda, lições e decisões **SHOULD** ser promovidas via `scripts/compound-and-refresh.sh` para `.whyloom/decisions/` e `delivery-graph/learnings/`, tornando-se recuperáveis por `npx dge learnings --about "<tema>"`.

---

## 2. Arquitetura em 5 Camadas (Layers)

| Layer | Nome | Responsabilidade | Componentes Concretos | Diretórios / Artefatos |
| :--- | :--- | :--- | :--- | :--- |
| **L1** | **Interface Humana & Handoff** | Conduzir visualmente a operação, renderizar mapas/slides e emitir comunicação executiva/técnica sem jargão. | Cockpit DGE-IF (`http://127.0.0.1:4175`), Brief-Spec (`Outcome Brief`), Archflow HTML, Status Semanal | `apps/cockpit/`, `docs/architecture/`, `docs/reports/weekly/`, `delivery-graph/reports/` |
| **L2** | **Governança & Orquestração** | Fechar contratos de intenção, controlar Gates 1–2, manter o DAG de entregas e sincronizar cards corporativos. | Intentwise (`validate_contract.py`), Delivery Graph (`dge` CLI, 10 `/dge-*` skills), ADO Link Sync | `.intentwise/`, `delivery-graph/graph.json`, `delivery-graph/sync/ado.json`, `scripts/ado-link-sync.py` |
| **L3** | **Memória, Agentes & Skills** | Fornecer grafo estrutural determinístico, decisões vigentes, onboarding Brownfield e especialistas Databricks/FinOps/ADO. | Whyloom, `databricks-specialist`, `databricks-finops-specialist`, `azure-devops-specialist`, Copilot Collection, Understand-Anything *(opt)* | `.whyloom/`, `whyloom.yaml`, `.agents/skills/`, `.github/agents/`, `.github/instructions/`, `scripts/onboard-existing.sh` |
| **L4** | **Engenharia de Dados (Databricks)** | Materializar pipelines Medallion Serverless, jobs de qualidade e contratos de dados YAML. | Databricks Asset Bundles (DABs), Spark Declarative Pipelines (`pyspark.pipelines`), Transformações Puras, Contratos YAML | `databricks.yml`, `resources/*.yml`, `src/databricks_factory/` |
| **L5** | **Provas, DevOps, FinOps & Segurança** | Executar provas L1–L3, automatizar CI/CD (Azure DevOps + GitHub Actions), aplicar guardrails FinOps e barrar segredos. | `pytest`, `dq_runner.py`, `finops_gate.py`, `billing_queries.sql`, `validate-archflow-versioning.py`, `secrets-scanner`, `azure-pipelines.yml`, `ci-dge-if.yml` | `tests/`, `src/databricks_factory/finops/`, `azure-pipelines.yml`, `.github/workflows/`, `.github/hooks/` |

---

## 3. Ciclo de Vida Operacional (Fases 0 a 4 + Loop de Aprendizado)

### Fase 0 — Onboarding Brownfield *(Projetos Existentes)*
- **Entrada:** Repositório de dados existente (sem documentação atualizada).
- **Execução:** `./scripts/onboard-existing.sh` (sem consumo de LLM na 1ª passada) — roda `whyloom index`, `whyloom map` e inventário determinístico. Opcionalmente ativa `Understand-Anything` ([`docs/UNDERSTAND_ANYTHING.md`](../UNDERSTAND_ANYTHING.md)).
- **Saída:** `.whyloom/cache/graph.sqlite` + `docs/architecture/initial-whyloom-map.html`.

### Fase 1 — Intake Incremental & Contrato de Intenção
- **Entrada:** Pasta de arquivos brutos `docs/raw_notes/**` (suporta subpastas livres por domínio/sprint/reunião) ou Work Item do Azure DevOps (`/azure-devops-task`).
- **Triagem Incremental (Zero-LLM):** Antes de chamar `/intentwise`, roda-se `.venv/bin/python scripts/intake-inventory.py scan` (ou botão na Fase 1 do Cockpit). O scanner calcula SHA-256 contra `docs/raw_notes/.intake-inventory.json`, classifica arquivos em `NEW`, `MODIFIED`, `UNCHANGED` e `DELETED` e passa ao LLM **somente o delta (`NEW` + `MODIFIED`)** — economizando tokens e evitando *context rot*. Após aprovar o contrato, `mark-processed --contract IW-<ID>` registra os novos hashes com rastreabilidade `arquivo → contrato`.
- **Execução:** Consulta `whyloom context` e `npx dge learnings --about "<tema>"`; executa `/intentwise` sobre o delta para eliminar ambiguidades de alto impacto (PII, SLA, reconciliação, schema).
- **Gate de Saída:** `validate_contract.py` **MUST** retornar `VALID` para o contrato em `.intentwise/ready/IW-<ID>-*.md`.

### Fase 2 — Planejamento em Grafo & Gates Humanos (Gates 1 e 2)
- **Entrada:** Contrato `.intentwise/ready/IW-<ID>-*.md` + impacto estrutural (`whyloom impact`).
- **Execução:** `/dge-deliver` (ou `/dge-plan-graph`) decompõe em `DEM → REQ → GAP → NODE` e `/ultrathink` avalia trade-offs arquiteturais.
- **Gate 1 (Demand Brief):** Humano valida entendimento de negócio e gaps antes de detalhar tarefas.
- **Gate 2 (Graph Brief):** Humano aprova os nós, dependências e níveis de prova (`L1`/`L2`/`L3`).
- **Opcional (Azure DevOps):** `scripts/ado-link-sync.py` vincula `Parent PBI ID` e `ado_task_id` reais em `graph.json` e `delivery-graph/sync/ado.json`.

### Fase 3 — Execução Delegada & Provas Físicas
- **Entrada:** Próximo nó `ready` retornado por `npx dge next`.
- **Execução:** Agente (`databricks-specialist` / `databricks-finops-specialist`) implementa apenas o escopo do nó respeitando `.github/instructions/*.instructions.md`.
- **Evidências Obrigatórias (`dge evidence run`):**
  - **L1 (Estrutural/Estático):** `databricks bundle validate --strict --target dev`, `npx dge validate`, `finops_gate.py`, `secrets-scanner`.
  - **L2 (Funcional/Determinístico):** `pytest -v`, `dq_runner.py --contract ...` (quarentena `<= 5%`, zero PII exposto, reconciliação `Silver == Gold`).
  - **L3 (Integração Cloud):** Execução real em workspace Databricks Serverless (`databricks bundle deploy/run`) quando autorizado.
- **Transição:** `npx dge done <NODE-ID>` só conclui quando `evidence.json` comprova sucesso.

### Fase 4 — Revisão, Handoff, Versionamento Visual & Aprendizado
- **Revisão & Aprendizado:** `/dge-review` + `./scripts/compound-and-refresh.sh` (promove `DEC-*` no Whyloom, atualiza `learnings/*.md` e regenera mapa HTML).
- **Handoff Padronizado:** `brief-spec` gera e valida `delivery-graph/reports/DEM-<ID>-outcome-brief.md` (`DONE` exige evidência `[direct/pass]`).
- **Guarda Archflow:** `.venv/bin/python scripts/validate-archflow-versioning.py` + `./scripts/archive-delivery.sh DEM-<ID> <modo>` versionam os visuais em `docs/architecture/vYYYY-MM-DD-DEM-<ID>/` sem sobrescrever entregas anteriores.
- **Status Semanal Automático:** `.venv/bin/python scripts/generate-weekly-status.py` gera slides executivos HTML (gestão) e relatório técnico Markdown em `docs/reports/weekly/<YYYY-Www>/`.

---

## 4. Especificação dos Gates Automatizados

| Gate | Ferramenta / Script | Critério de Aprovação (`PASS`) | Ação em Caso de Falha |
| :--- | :--- | :--- | :--- |
| **G-INT** | `validate_contract.py` | Frontmatter completo, `AC01..ACN`, `Disposition` válida | Bloqueia passagem para Fase 2 |
| **G-DGE** | `npx dge validate` | Schema de `graph.json` válido, sem ciclos, evidências presentes em nós `done` | Bloqueia PR e fechamento |
| **G-DAB** | `databricks bundle validate --strict` | `Validation OK!` sem erros nem warnings depreciados | Bloqueia CI/CD e deploy |
| **G-DQ** | `pytest -v` + `dq_runner.py` | 100% testes passando, quarentena `<= 5%`, PII com SHA-256, `Silver == Gold` | Bloqueia transição `verified → done` |
| **G-FIN** | `finops_gate.py` | `passed: true` contra `finops_budget.yaml` (Serverless, tags, sem `continuous` em `dev`, teto de tokens) | Bloqueia PR e Cockpit alerta |
| **G-ARC** | `validate-archflow-versioning.py` | `status: CLEAN` ou `ARCHIVED` (hash de `architecture-diagram.html` já salvo em `docs/architecture/v*/`) | Bloqueia (`exit 1`) e exibe alerta no Cockpit |
| **G-SEC** | `.github/hooks/` (`secrets-scanner`) | 0 credenciais/PATs/tokens hardcoded | Bloqueia commit/PR |

---

## 5. Contratos de Dados e Interfaces (I/O)

- **Matriz completa de entradas e saídas:** [`docs/ARCHITECTURE-LAYERS-IO.md`](../ARCHITECTURE-LAYERS-IO.md).
- **Manifesto validável por código:** [`docs/spec/factory-blueprint.yaml`](factory-blueprint.yaml) (validado automaticamente por `scripts/validate-factory-spec.py` e `tests/test_factory_spec.py`).
- **Interface HTTP local do Cockpit (`apps/cockpit/server/index.mjs`):** porta padrão `4175` (`http://127.0.0.1:4175`), operando como projeção visual sobre os arquivos do Git e disparando exatamente os mesmos scripts CLI da fábrica.

---

## 6. Glossário Rápido (Para Pessoas de Negócio e Tecnologia)

- **DABs (Databricks Asset Bundles):** receita em texto (`databricks.yml`) que cria pipelines e jobs Databricks de forma repetível via Git.
- **Medallion (Bronze / Silver / Gold):** organização de dados em 3 estágios — dado bruto (Bronze), limpo/deduplicado/sem PII exposto (Silver) e pronto para indicadores de negócio (Gold).
- **Gate:** ponto de parada obrigatório onde humanos ou testes automáticos aprovam antes de avançar.
- **Evidência Física (`evidence.json`):** arquivo gravado em disco com o resultado real de um comando/teste executado, impedindo que a IA apenas "diga" que funcionou.
- **Brownfield:** projeto de dados que já existe antes da adoção da fábrica.
- **FinOps Gate:** verificador automático que impede configurações caras na nuvem ou consumo descontrolado de tokens de IA.

---

## 7. Evolução Enterprise (`v3.0 → v4.4.0`)

- **Portal Dual 24/7 no Databricks Apps (`apps/factory_portal`, `:4185` / 1-slot HTTPS + SSO + OBO):** publicado ao vivo em `https://fabrica-dge-portal-dev-<workspace-id>.aws.databricksapps.com` via `bash apps/factory_portal/deploy-databricks-app.sh dev dbx-workshop`, separando **🏭 Fábrica Agêntica de Dados** e **📊 Estúdio Exclusivo Power BI**, com consulta OBO real no Serverless SQL Warehouse (`fallback: None`), persistência durável em **Unity Catalog Volume via Databricks Files API** (`uc_securable: VOLUME` + hidratação automática de notas/backlog após restart) e targets DABs `dev` / `hml` / `prod`.
- **Motor Universal Power BI (`scripts/pbi-universal-engine.py` + `pbixray 0.15+` de fábrica):** extrator automático `.pbix` (DAX, colunas/tabelas calculadas, M, RLS `roles/*.tmdl`, relacionamentos) e `.pbit` lossless → TMDL + PBIR (em memória, Zero-Git + `GET /api/pbi-universal/capabilities`), criação do zero (`--strict`), **`Layout Lock`** (`0` visuais originais alterados), **Espelho Fiel Posicionado (`X, Y, W, H` reais + tema `BaseThemes` + dados reais `--ground-truth-json`)** e 3 modelos adicionais em HTML/React.
- **Homologador DAX Headless Read-Only (`scripts/pbi-dax-homologator.py`) & Paridade 5 Pontas com Genie (`scripts/genie-parity-validator.py`):** 100% compatível com Windows corporativo (zero Editor DAX/GUI; sonda PowerShell Read-Only para porta local SSAS `msmdsrv.port.txt` + Fabric XMLA REST) com trava **`FILTER_CONTEXT_MISMATCH`** (`--date-start`/`--date-end`) e **prova autônoma 5 pontas** (`103` comparações locais + `9` ao vivo com `0` divergências entre Power BI ↔ Unity Catalog Metric View ↔ **Databricks Genie Ao Vivo** `<GENIE_SPACE_ID>` ↔ React ↔ HTML, registrada em `docs/GENIE-PARITY-PROOF.md`).
- **Operação & Qualidade:** Ontologia `100/100 A+`, Setup Windows 1-clique (`scripts/setup-windows.ps1`), Cron Semanal + Alertas (`.github/workflows/weekly-status-and-alerts.yml`), **40/40 Pytest** (incl. E2E HTTP do Portal, extração `pbixray` completa e Paridade 5-way), **12/12 Linux Docker QA** e **Guia + RACI** (`docs/USER-PLAYBOOK.md`).
