# Guia Rápido de Uso — Fábrica Agêntica de Dados + Estúdio Power BI (`v6.1.0`, evoluindo `v5.4.0` → `v5.5.0` → `v5.6.2` → `v6.0.0`)

Este guia explica em **2 minutos** como qualquer pessoa (negócio, gestão ou engenharia) instala e opera a plataforma no dia a dia.

---

## 1. Modelos de Instalação (6 Opções) & Perfis de Compliance Autônomos

| # | Modelo | Comando Principal | Compliance Autônomo |
| :-: | :--- | :--- | :--- |
| **1** | **Local Dev (macOS / Linux — `.venv` + Node 22)** | `python3 -m venv .venv && .venv/bin/pip install -e ".[dev]"` · `node apps/factory_portal/server/index.mjs` (`http://127.0.0.1:4185/`) | **Perfil 1 (`standard`)** |
| **2** | **Windows Corporativo (1-Clique sem Admin & Modo Zero-Shell)** | `powershell -ExecutionPolicy Bypass -File scripts\setup-windows.ps1` *(sem shell: `scripts\run-local-gates.ps1`)* | **Perfil 2 (`no-hooks`)** *(auto sem POSIX)* |
| **3** | **Container Docker (Paridade Linux 1:1 com CI)** | `docker compose run --rm qa` · `docker compose up portal` (`:4185`) / `bi-app` (`:4180`) / `cockpit` | **Perfil 1 (`standard`)** *(isolado, `127.0.0.1`)* |
| **4** | **Databricks Apps (1 Slot Corporativo 24/7)** | `bash apps/factory_portal/deploy-databricks-app.sh dev <PROFILE>` | **Perfil 2 (`no-hooks`)** (`databricks-apps`) |
| **5** | **Databricks Asset Bundles — DABs (Pipelines, FX & Jobs)** | `databricks bundle validate --strict --target dev --var warehouse_id=<ID> --var alert_email=<EMAIL>` → `bundle deploy` → `bundle run` | Serverless + tags `INV-04` |
| **6** | **CI/CD Corporativo & Ambiente DLP (`zero-trace`)** | Ativar `.github/workflows/ci-*.yml` / `azure-pipelines.yml` · DLP: `python scripts/configure-compliance-mode.py --mode zero-trace --apply` | **Perfil 3 (`zero-trace`)** *(só `stdout_sha256`)* |

### Perfis de Compliance Autônomos (Skills, Hooks & Rastro em Arquivo)
A fábrica começa sempre no **Perfil 1 (`standard`)** e adapta autonomamente conforme o ambiente (`python scripts/configure-compliance-mode.py --mode auto [--apply]`):
- **`standard` (Perfil 1 — Padrão):** Skills + Hooks locais + rastro completo de governança.
- **`no-hooks` (Perfil 2 — Sem Hooks):** automático em Windows sem shell POSIX / `ConstrainedLanguage` / `databricks-apps` / `FACTORY_ALLOW_HOOKS=0`. Arquiva `.github/hooks` em `.github/hooks.disabled` (100% reversível, zero perda de arquivos).
- **`zero-trace` (Perfil 3 — Corporativo Restrito / DLP):** automático com `FACTORY_ALLOW_FILE_TRACE=0`, `FACTORY_PII_STRICT=1`, `CORPORATE_DLP_MODE=1` ou workspace read-only. Sem hooks e sem `stdout` bruto em arquivo (grava apenas `exit_code`, contagens e `stdout_sha256`).

### Atalhos Windows sem Shell (`BaseContainer`) & Migração Power BI
```powershell
# Se o agente do VS Code / Copilot estiver sem shell por bloqueio de BaseContainer:
powershell -ExecutionPolicy Bypass -File scripts\run-local-gates.ps1
# Preflight operacional (bloqueia raiz Git igual ao diretório home) + Orquestrador E2E Power BI (v5.4.0 / v5.5.0 / v6.0.0 + Data Show):
python scripts/preflight-check.py --offline
python scripts/pbi-migration-orchestrator.py --input caminho/modelo.pbit --out-dir out_preview/
python scripts/pbi-bind-data.py --input out_sql_run/ --out-dir out_preview/ --title "Relatorio"
python scripts/pbi-preview-server.py serve --dir out_preview/ --port 8088
# Runbook passo a passo para Copilot CLI no Windows: docs/COPILOT-CLI-MIGRATION-RUNBOOK.md
```
> O script `scripts\run-local-gates.ps1` grava toda a saída em `.tmp-last-run.log` (ignorado pelo `.gitignore`), permitindo ao Copilot ler o log direto do disco e concluir o ciclo TDD sem precisar de terminal próprio.

---

## 2. Qual ambiente escolher na tela inicial?

Ao abrir o Portal, você escolhe entre **2 ambientes separados** (ou alterna no topo da barra lateral a qualquer momento):

### 🏭 Ambiente 1 — Fábrica Agêntica de Dados (Projetos Databricks)
Use para conduzir **novas demandas ou evoluir projetos existentes** no Databricks com agentes:

1. **Passo 1 — Entrada & Entendimento:**
   - Salve notas brutas de negócio em `docs/raw_notes/` (pode organizar por subpastas).
   - Clique em **Escanear Delta Incremental**: a fábrica usa SHA-256 para ler **somente arquivos novos ou alterados** (sem reler o passado).
   - Para projetos já existentes (*Brownfield*), clique em **Reindexar Projeto Existente** e explore o mapa de impacto (`Whyloom`).
2. **Passo 2 — Spec, Agentes & DevOps:**
   - Veja todas as demandas e tarefas em cartões legíveis (sem JSON cru).
   - Valide que o diagrama de arquitetura (**Archflow**) está versionado.
   - Vincule cada atividade da fábrica ao card correspondente do **Azure DevOps**.
3. **Passo 3 — Databricks & FinOps:**
   - Clique em **Rodar Todos os 4 Gates Agora** para validar Qualidade de Dados (DQ), Orçamento Serverless (FinOps), Spec da Fábrica e Suíte Pytest (L1/L2).
4. **Passo 4 — Aprendizado & Status Semanal:**
   - Clique em **Executar Aprendizado & Atualizar Grafos** para consolidar lições aprendidas.
   - Clique em **Gerar Status Semanal Agora** para produzir automaticamente o relatório técnico e os slides semanais para gestão.

---

### 📊 Ambiente 2 — Estúdio Exclusivo Power BI & Modernização
Use para **governar, evoluir e modernizar dashboards Power BI via código** (sem abrir o Power BI Desktop):

1. **Passo 1 — Diagnóstico & Portfólio (com Aprovação Humana):**
   - No **Portfólio Interativo**, escolha para cada KPI: **Manter**, **Otimizar** ou **Descontinuar** (medidas usadas por outras ficam **protegidas automaticamente**).
   - Salve suas decisões no backlog (`docs/POWERBI-ASSESSMENT-BACKLOG.yaml`) e clique em **Aplicar Melhorias Aprovadas** — somente o que você aprovou é modificado, com validação de regressão automática.
   - Para arquivos reais confidenciais, faça upload do seu **`.pbit` privado**: ele é processado **100% em memória** e descartado em seguida (**Zero-Git**).
2. **Passo 2 — Melhorar & Recriar BI:**
   - Rode a **Suíte de Regressão R1–R6** para provar que nenhuma fórmula, visual ou layout quebrou.
   - Injete novos KPIs via código no seu `.pbit` e baixe o arquivo recriado pronto para abrir no Power BI Desktop/Web.
3. **Passo 3 — Ontologia & Databricks Genie:**
   - Consulte o glossário PT-BR/EN, as regras LGPD e o score de prontidão (**100/100 A+**).
   - Teste perguntas em português convertidas em SQL `MEASURE()` ou abra diretamente o **Genie Space ao vivo** no Databricks.
4. **Passo 4 — Prova 5 Pontas (com Genie Ao Vivo) & BI Vivo:**
   - Execute a **Conciliação Autônoma 4 Pontas** (`--date-start`/`--date-end` com trava `FILTER_CONTEXT_MISMATCH`) e a **Paridade 5ª Ponta com Databricks Genie** (`scripts/genie-parity-validator.py --live` — comparações locais 4-way e comparações ao vivo da Genie reportadas separadamente, com expiração de 7 dias, entre **Power BI ↔ Databricks Unity Catalog ↔ Genie Ao Vivo ↔ React App ↔ HTML**).
   - No Windows corporativo, gere o script PowerShell Read-Only (`pbi-dax-homologator.py`) para coletar o Ground-Truth da porta SSAS local sem nunca operar o Editor DAX via GUI e compare visualmente no Passo 4.

---

## 3. Estúdio Power BI Universal (`.pbix`, `.pbit`, Layout Lock & 4 Modelos Web)
- **Envio de `.pbix` ou `.pbit` sem saber exportar TMDL (com `pbixray 0.15+` de fábrica):** no Passo 1 do Estúdio Power BI, basta enviar o arquivo — a fábrica extrai automaticamente tabelas, colunas/tabelas calculadas DAX, medidas DAX, relacionamentos, Power Query (M), regras RLS (`roles/*.tmdl`), páginas/coordenadas (`X,Y,W,H`), tema e janela de datas em memória (**Zero-Git**). Você pode auditar todas as capacidades ativas a qualquer momento via `GET /api/pbi-universal/capabilities` ou `python scripts/pbi-universal-engine.py capabilities`.
- **Trava de Layout Original (`Layout Lock`):** ao alterar indicadores no Passo 2, a fábrica comprova que **0 visuais originais foram deslocados ou apagados**.
- **Criar do Zero & 4 Modelos Sugeridos (HTML/React):** crie um Power BI do zero (`.pbit` / `.pbip.zip` validado `--strict`) ou escolha entre os 4 modelos modernos em HTML/React (*Espelho Original*, *Executivo Clean*, *Operacional Drill-Down*, *Dark Databricks App*), todos com `0,00%` de divergência.

---

## 4. Matriz RACI & Boas Práticas de Operação Diária

| Atividade | Negócio / PO | Engenharia de Dados / BI | FinOps / Governança |
|---|---|---|---|
| Cadastrar demanda bruta (`docs/raw_notes/`) | **R / A** | C | I |
| Aprovar Spec / Portfólio Keep-Retire no Portal | **A** | **R** | C |
| Revisar PR, Gates L1/L2/R1–R6 e promoção `dev → hml → prod` | I | **R / A** | C |
| Monitorar Cron Semanal, FinOps Budget e Drift de BI | I | C | **R / A** |

- **Nunca commite `.pbit` ou `.pbix` privados** — use sempre o modo em memória do Estúdio Power BI.
- **Em Databricks Apps**, `FACTORY_STATE_DIR` aponta para um **Unity Catalog Volume exclusivo** (`/Volumes/main/orders_medallion_<target>/portal_state`) sincronizado automaticamente via **Databricks Files API** (`uc_securable: VOLUME` / `WRITE_VOLUME`), separado de `raw_landing` e garantindo persistência durável após restarts do container.
- **Mantenha a Ontologia como fonte única de verdade** — novos indicadores entram primeiro em `ontology/orders_ontology.yaml` e na Unity Catalog Metric View, propagando para Power BI, React, HTML e Genie.


---

## 5. Governança de Fluxo, Alertas & Operação Cloud (`v5.3.1`)

- **Gate de Fluxo Obrigatório no CI (`scripts/validate-factory-flow-gate.py`):** qualquer alteração em `src/`, `resources/`, `apps/`, `ontology/`, `scripts/`, `databricks.yml`, `.github/`, `bi/` ou `azure-pipelines.yml` é auditada commit a commit e exige demanda aberta `DEM-###` + contrato aprovado (`.intentwise/`) no DGE-IF, ou `Task-Spec` selada Tier 1 (`tasks/T-*.md`) cobrindo os caminhos no EDD — exceções emergenciais exigem arquivo estruturado `FLOW-WAIVER-FILE: docs/flow-waivers/<id>.yaml` (`reason`, `owner`, `files`, `expires_on` válido).
- **Auditoria e Reexecução de Evidências DGE (`scripts/validate-dge-evidences.py --rerun`):** impede que comandos triviais/no-op (como `echo ok`) fechem nós do Delivery Graph e reexecuta os testes gravados no CI Linux.
- **Aceite Independente no EDD:** quem implementa roda `./bin/taskspec validate` e `./bin/taskspec run`, mantendo `accepted: false` até outro revisor executar `./bin/taskspec accept`.
- **Destinatário de Alertas (`alert_email`):** nunca commitar e-mails pessoais no Git; injete no deploy via `BUNDLE_VAR_alert_email` ou `--var alert_email=...` (`scripts/resolve-target-config.py` reprova vazio ou `*@example.com` em `hml`/`prod`).
- **Capacidades Cloud no Portal Databricks Apps:** ações que dependem de binários locais (`dge`, `whyloom`, `pytest`) são reportadas em `capabilities`, retornam `HTTP 501 (CAPABILITY_UNAVAILABLE_IN_CLOUD)` e aparecem desabilitadas na UI com explicação clara; `intake-scan` varre automaticamente `FACTORY_STATE_DIR/docs/raw_notes` e `propose-pr` lista apenas os arquivos realmente alterados em `git status --short`.
- **Status Semanal Real (`scripts/generate-weekly-status.py`):** lê `delivery-graph/graph.json` no DGE-IF ou `tasks/_state.yaml` no EDD (nunca `0/0`), calcula o próximo marco dinamicamente e destaca commits sem ID de demanda/tarefa como pendência de governança.


---

## 6. Apresentações Interativas (`docs/architecture/` & `/apresentacoes/`)

| Apresentação | Público-Alvo | O que Mostra |
| :--- | :--- | :--- |
| **[Central Unificada (`00-central-apresentacoes.html`)](architecture/00-central-apresentacoes.html)** | Todos os Públicos | **Ponto de entrada único** com índice central, mini-fluxograma animado e viewer integrado para todos os decks (`01`–`06` + Demo HTML). |
| **[Deck 06 — Entregáveis, 6 Modelos de Instalação & Personas (`DE · DA · AI · FDE`)](architecture/06-entregaveis-fluxo-agentico-personas.html)** | DE, DA, AI Eng & FDE | Catálogo dos 12 entregáveis finais, fluxograma agêntico clicável, matriz Layers×Gates, guia por persona e Slide 6 filtrável com os 6 modelos de instalação. |
| **[Deck 05 — Visão Executiva (Sem Código)](architecture/05-visao-executiva-sem-codigo-modulos-e-fluxos.html)** | Diretoria, Gestão & Negócio | Jornada animada pelas 7 estações, analogias sem jargão, Antes vs. Depois interativo e os 5 escudos corporativos. |
| **[Deck 04 — Módulos, Conversas & Comandos](architecture/04-modulos-conversas-comandos-e-resultados.html)** | Engenharia, Arquitetura & QA | Mapa clicável dos 7 subsistemas, entradas/saídas, catálogo copiável de comandos e vereditos `PASS`/`FAIL`. |
| **[Deck 03 — Funcionamento no Databricks](architecture/03-funcionamento-fabrica-agentica-databricks.html)** | Negócio + Tecnologia | Visão unificada das 5 camadas, Medallion, Power BI-as-Code, Portal Dual e comparação DGE-IF vs. EDD. |
| **[Deck 01 — Fluxo DGE-IF](architecture/01-fluxo-entrega-dge-if.html)** | Time de Entrega Ágil | As 4 fases do DGE-IF, Intentwise, Whyloom, auditoria de evidências no CI e Power BI Universal. |
| **[Deck 02 — Fluxo EDD (`Task-Spec` HMAC + Converge)](architecture/02-fluxo-entrega-edd-converge.html)** | Alta Criticidade & Auditoria | Task-Spec HMAC Tier 1, Hidden Holdouts, integridade de aceite no CI e nota transparente sobre `cvg/`. |
