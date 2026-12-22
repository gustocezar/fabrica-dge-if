<p align="center">
  <img src="assets/flow-applicability.svg" alt="Fluxo Moderno de Aplicabilidade — Fábrica Agêntica DGE-IF para Databricks" width="100%" />
</p>

<h1 align="center">Fábrica Agêntica DGE-IF — Projetos de Dados em Databricks</h1>

<p align="center">
  <strong>Intenção governada por humanos, arquitetura deliberada, execução delegada a agentes e conclusão provada por evidências físicas.</strong>
</p>

<p align="center">
  <img alt="Databricks Serverless + DABs" src="https://img.shields.io/badge/Databricks-Serverless%20%2B%20DABs-FF3621?style=flat-square" />
  <img alt="Framework DGE-IF" src="https://img.shields.io/badge/Framework-DGE--IF-00D4FF?style=flat-square" />
  <img alt="Cockpit React + Vite" src="https://img.shields.io/badge/Cockpit-React%20%2B%20Vite%20%2B%20Node-3FB950?style=flat-square" />
  <img alt="Provas L1-L3" src="https://img.shields.io/badge/Evid%C3%AAncias-L1%20%E2%86%92%20L3-A78BFA?style=flat-square" />
  <img alt="Python 3.11+" src="https://img.shields.io/badge/Python-3.11%2B-3776AB?style=flat-square" />
</p>

---

## Em 30 segundos (sem tecniquês)

Pense nesta fábrica como uma **reforma com planta aprovada, vistoria independente e manual entregue no final**:

1. **Combinar o pedido antes de construir:** você descreve o que o negócio precisa em português normal; a IA tira apenas as dúvidas importantes e escreve um combinado claro. Nada começa sem seu clique de aprovação.
2. **Checar a planta para não quebrar nada:** a memória do projeto analisa tudo o que já existe para mostrar o que pode ser afetado antes de mexer em qualquer pipeline.
3. **Aprovar o plano de etapas:** o pedido é dividido em etapas pequenas (receber dados → limpar e proteger PII → calcular o indicador Gold) e você valida o plano nos **2 Gates humanos**.
4. **Construir e provar com testes reais:** os agentes constroem os pipelines Databricks e só podem encerrar quando provas reais (testes unitários, reconciliação financeira e validação DABs) ficam gravadas no repositório.
5. **Resumo executivo e mapa visual versionado:** cada entrega gera um resumo claro (`Outcome Brief`), um desenho animado da transformação Medallion e um snapshot imutável no Git.

---

## Desenho de Fluxo Moderno — Aplicabilidade do Framework em Databricks

```mermaid
flowchart LR
    subgraph F1["1. Intenção & Impacto"]
        N["docs/raw_notes/<br/>Pedido de Negócio"] --> WL1["Whyloom<br/>context + impact"]
        WL1 --> IW["/intentwise<br/>Contrato em drafts/"]
        IW --> AD{"Aprovar & Diferir<br/>ready/"}
    end

    subgraph F2["2. Deliberação & 2 Gates"]
        AD --> UT["/ultrathink<br/>Trade-offs & ADR (opt)"]
        UT --> G1{{"Gate 1<br/>Demand Brief + Gaps"}}
        G1 -->|Aprovo| G2{{"Gate 2<br/>Árvore de Nós + Provas"}}
    end

    subgraph F3["3. Execução Databricks & Provas L1-L3"]
        G2 -->|Aprovo| EX["/dge-execute-graph<br/>databricks-specialist"]
        EX --> MED["DABs Serverless SDP<br/>Bronze → Silver → Gold"]
        MED --> EV["Provas Físicas L1-L3<br/>bundle validate · pytest · dq_runner"]
        EV --> RV["/dge-review + /dge-compound<br/>whyloom reflect/accept"]
    end

    subgraph F4["4. Handoff & Versionamento"]
        RV --> BS["Brief-Spec<br/>Outcome Brief + PDF/Teams/Slack"]
        RV --> AF["Archflow<br/>/archflow-walkthrough &amp; slides"]
        AF --> AR["archive-delivery.sh<br/>docs/architecture/vYYYY-MM-DD-DEM-id/"]
    end

    CP["Cockpit Web Local<br/>localhost:4175 (React + Vite + Node)"] -. "conduz e observa sobre o Git" .-> F1
    CP -.-> F2
    CP -.-> F3
    CP -.-> F4
```

---

## Catálogo Completo de Funcionalidades, Capacidades e Resultados Esperados

| Pilar / Módulo | Funcionalidade / Comando | O que faz | Resultado Esperado (Evidência / Entregável) | Status |
| :--- | :--- | :--- | :--- | :---: |
| **1. Governança de Intenção (`Intentwise`)** | `/intentwise` + `validate_contract.py` | Analisa requisitos em `docs/raw_notes/` + código atual, define a fronteira de decisão (PK, deduplicação, PII, SLA, backfill) e executa preflight semântico contra critérios vagos. | Contrato aprovado em `.intentwise/ready/` com critérios verificáveis (`L1–L3`) e zero alteração de código antes do aceite. | ✅ Ativo |
| **1. Governança de Intenção (`Intentwise`)** | Ciclo `drafts → ready → active → completed` | Trava o worktree até o comando `Approve this contract, but defer implementation.`, garantindo handoff limpo para os Gates do DGE. | Rastreabilidade completa de contratos imutáveis em `.intentwise/completed/` e conhecimento atual em `.intentwise/knowledge/`. | ✅ Ativo |
| **2. Memória & Impacto (`Whyloom`)** | `whyloom index` + Git Hooks (`post-commit`, `post-merge`, `post-checkout`) | Constrói grafo determinístico local (zero LLM) de arquivos Python, símbolos, chamadas, `databricks.yml`, `resources/*.yml` e contratos YAML. | Índice SQLite sempre atualizado automaticamente a cada commit (`.whyloom/cache/graph.sqlite`) e saúde verde no `whyloom doctor`. | ✅ Ativo |
| **2. Memória & Impacto (`Whyloom`)** | `whyloom context`, `impact`, `explain`, `path`, `flow` | Retorna pacote compacto de contexto para o agente e calcula o raio de impacto antes de alterar uma transformação ou contrato. | Redução drástica de regressões em pipelines downstream e menor consumo de tokens por consulta estruturada. | ✅ Ativo |
| **2. Memória & Impacto (`Whyloom`)** | `whyloom propose`, `reflect`, `accept`, `learnings --changed`, `validate`, `map` | Captura comentários `WHY:`/`DECISION:`/`HACK:`, audita arquivos alterados sem justificativa, exige aceite humano do *porquê* e gera mapa HTML navegável. | Memória arquitetural auditável em `.whyloom/decisions/` + `whyloom-map.html` versionado a cada entrega. | ✅ Ativo |
| **3. Orquestração & Provas (`Delivery Graph`)** | `/dge-deliver` (Maestro com **Gate 1** e **Gate 2**) | Conduz do contrato pronto ao `done` parando em exatamente 2 aprovações humanas: **Demand Brief** (requisitos + gaps) e **Graph Brief** (nós + validações). | Plano de entrega estruturado em `delivery-graph/graph.json` (fonte única da verdade) sem microgerenciamento. | ✅ Ativo |
| **3. Orquestração & Provas (`Delivery Graph`)** | `/dge-execute-graph`, `/dge-work-node`, `dge next`, `dge evidence run` | Executa nós prontos em ordem de dependência (Bronze → Silver → Gold → DQ) e bloqueia a transição para `done` se não houver evidência física gravada no disco. | Artefatos de prova L1–L3 persistidos em `delivery-graph/demands/DEM-<id>/evidence/NODE-<id>/` (`evidence.json`, `verification.md`). | ✅ Ativo |
| **3. Orquestração & Provas (`Delivery Graph`)** | `/dge-review`, `/dge-compound`, `/dge-status`, `dge validate`, Viewer Offline | Audita cobertura/riscos da demanda, destila lições reutilizáveis, valida integridade/ciclos do grafo e atualiza o dashboard HTML offline. | Relatórios em `delivery-graph/reports/`, lições em `delivery-graph/learnings/` e painel interativo em `delivery-graph/view/index.html`. | ✅ Ativo |
| **3. Orquestração & Provas (`Delivery Graph`)** | `/dge-sync` (`dge sync ado` / `linear`) & Control Plane (`dge govern` / `orchestrate`) | Gera payloads revisáveis (*dry-run*) mapeando Demands→Features e Nodes→Tasks no Azure DevOps/Linear; suporta governança adaptativa de modelos. | `delivery-graph/sync/ado.json` pronto para sincronização corporativa mantendo o Git como autoridade única. | ⚙️ Configurável |
| **4. Engenharia & Especialistas (`Copilot Collection`)** | **`databricks-specialist`** + Instructions automáticas (`databricks`, `sql`, `data-contracts`, `python`) | Injeta automaticamente padrões Databricks Serverless, DABs (`${var.catalog}.${var.schema}`), SDP (`pyspark.pipelines`), Liquid Clustering e SQL limpo. | Código consistente de alto padrão sem depender do usuário repetir boas práticas em cada prompt. | ✅ Ativo |
| **4. Engenharia & Especialistas (`Copilot Collection`)** | `/ultrathink`, `/code-review`, `/simplify`, `/adr-write`, `/pr-validation-gate`, `/explore` | Deliberação estruturada com 3+ opções e matriz de trade-offs, revisão de PR em 8 categorias, remoção de duplicação e registro de ADRs. | Decisões arquiteturais documentadas e PRs revisados contra bugs, custo desnecessário e falhas de segurança. | ✅ Ativo |
| **4. Engenharia & Especialistas (`Copilot Collection`)** | Hooks `secrets-scanner` e `kb-staleness-warning` + `/kb-revalidate` | Varre vazamento de tokens, PATs e connection strings no fim da sessão e alerta quando bases de conhecimento passam de 90 dias. | Prevenção automática contra vazamento de credenciais e código baseado em SDKs obsoletos. | ✅ Ativo |
| **5. Núcleo Databricks (DABs + Medallion)** | `databricks.yml` + `resources/orders_medallion.pipeline.yml` + `orders_quality_job.job.yml` | Define declarativamente pipeline **Serverless SDP** (`bronze_orders_raw` → `silver_orders_clean` → `gold_daily_orders_revenue`) + Job Serverless de Data Quality. | Infraestrutura como código validável via `databricks bundle validate --strict --target dev` e implantável em `dev`/`prod`. | ⚙️ Conectar perfil |
| **5. Núcleo Databricks (DABs + Medallion)** | `orders_contract.yaml` + `orders_medallion.py` + `dq_runner.py` + `pytest` | Separa lógica pura de deduplicação por `updated_at`, hash SHA-256 de PII e reconciliação financeira para provas locais determinísticas (L2). | `pytest` (4/4 passando) + relatório JSON de qualidade confirmando reconciliação `Silver == Gold` e zero PII exposto. | ✅ Ativo |
| **6. Handoff & Alertas (`Brief-Spec 0.6.0`)** | `/brief-spec`, `/outcome-brief`, `/session-checkpoint`, `brief-spec export / notify / explain` | Padroniza todo fechamento em 7 campos (`Status → Outcome → Human action → Proof → Gaps → Next → Open`), exigindo `[direct/pass]` para `DONE`; exporta HTML/PDF/MP3 e alerta Slack/Teams. | Comunicação previsível e honesta para gestores/stakeholders com checagem de `git diff` e bloqueio de segredos. | ✅ Ativo *(alertas: ⚙️)* |
| **7. Visualização & Versionamento (`Archflow`)** | `/archflow`, `/archflow-slides`, `/archflow-diagram`, `/archflow-walkthrough` + `scripts/archive-delivery.sh` | Lê o código real e gera diagramas animados HTML — incluindo **walkthrough Medallion** mostrando um registro se transformando camada a camada — e arquiva snapshots datados. | Pasta imutável `docs/architecture/vYYYY-MM-DD-DEM-<id>/` com slides, status do grafo e mapa Whyloom sem sobrescrita. | ✅ Ativo |
| **8. Cockpit Gráfico Local (`apps/cockpit/`)** | App Web React + TypeScript + Vite + API Node (`localhost:4175`) | Conduz as **4 Fases do Playbook**, cria notas em `docs/raw_notes/`, roda comandos allowlisted (`whyloom`, `dge`, `pytest`, `dq-gate`, `bundle validate`) e embute os visuais HTML em abas. | Interface visual amigável para time de dados + negócio operar a fábrica sem banco paralelo (100% sobre o Git). | ✅ Ativo |
| **9. Paralelismo & Onboarding Avançado** | `AgentDash` (worktrees paralelos) + `Understand-Anything` (tours & domínio de negócio) | Monitora múltiplos agentes simultâneos detectando colisões de arquivo antes do merge; gera grafo educativo + visão de domínios para PMs e onboarding Brownfield. | Escala segura para times paralelos e aceleração de onboarding em repositórios legados Databricks. | 🔌 Opcional |

---

## Aplicabilidade em Projetos de Dados (3 Cenários)

| Cenário | Como aplicar este repositório | Resultado Prático |
| :--- | :--- | :--- |
| **Greenfield (Novo Produto de Dados)** | Crie um novo repo a partir deste template, escreva os requisitos em `docs/raw_notes/` e conduza pelo Cockpit (`Fase 1 → Fase 4`). | Pipeline Medallion Serverless já nasce com contrato de dados, provas L1–L3, memória Whyloom e slides versionados. |
| **Brownfield (Pipelines Legados)** | Rode `whyloom onboard --root .` + `whyloom propose` (e opcionalmente `/understand-domain` via `Understand-Anything`) antes de criar a primeira demanda DGE. | Mapa determinístico do legado + rationale recuperado + evolução incremental sem quebrar tabelas existentes. |
| **Evolução Contínua / Novos KPIs** | Consulte `whyloom impact`, adicione demanda aditiva (`npx dge add-demand`), prove o delta e arquive com `./scripts/archive-delivery.sh DEM-<id>`. | Histórico completo de todas as entregas, decisões e regressões evitadas no Git. |

---

## Apresentações Executivas Incluídas

Disponíveis em `docs/architecture/` (abra localmente no navegador para navegação por slides e animações):

* [01-fluxo-entrega-dge-if.html](docs/architecture/01-fluxo-entrega-dge-if.html) — **Fluxo Executivo de Entrega DGE-IF** (simulador animado das 4 Fases, 2 Gates e Provas L1–L3)
* [03-funcionamento-fabrica-agentica-databricks.html](docs/architecture/03-funcionamento-fabrica-agentica-databricks.html) — **Como a Fábrica Funciona na Prática** (inclui **Slide 2 sem termos técnicos** para áreas de negócio + walkthrough Medallion interativo)
* [initial-whyloom-map.html](docs/architecture/initial-whyloom-map.html) — **Mapa Inicial de Código & Dependências (Whyloom)**

---

## Início Rápido

```bash
# 1. Ativar ambiente Python local
source .venv/bin/activate

# 2. Validar saúde completa da fábrica (DGE + Whyloom + Provas L2)
npx dge validate
whyloom doctor
pytest -v
python src/databricks_factory/quality/dq_runner.py \
  --contract src/databricks_factory/contracts/orders_contract.yaml

# 3. Subir o Cockpit Gráfico Local (http://127.0.0.1:4175)
npm run cockpit:dev
```

### Conectar ao seu Workspace Databricks (Prova L3)
Edite `databricks.yml` configurando `workspace.profile`, `catalog`, `schema` e `warehouse_id`, e execute:
```bash
databricks bundle validate --strict --target dev
databricks bundle deploy --target dev
databricks bundle run orders_medallion_orchestrator --target dev
```

---

## Estrutura do Repositório

```text
fabrica-dge-if/
├── assets/flow-applicability.svg   # Diagrama vetorial moderno do fluxo DGE-IF
├── apps/cockpit/                   # Cockpit Web Local (React + TypeScript + Vite + Node API)
├── .github/                        # Skills (dge-*, intentwise, whyloom, archflow*, ultrathink...),
│                                   # agentes (databricks-specialist + Copilot Collection), instructions & hooks
├── .agents/skills/                 # Espelho portável para Codex / Agent Skills + Brief-Spec
├── .intentwise/                    # Contratos: drafts/ → ready/ → active/ → completed/ + knowledge/
├── .whyloom/                       # Memória canônica de decisões e restrições arquiteturais
├── delivery-graph/                 # graph.json (fonte única), demands/evidence/, learnings/, view/index.html
├── docs/
│   ├── raw_notes/                  # Requisitos brutos de negócio (incl. exemplo DEM-001)
│   ├── architecture/               # Apresentações executivas e snapshots versionados por demanda
│   └── UNDERSTAND_ANYTHING.md      # Guia de ativação para onboarding Brownfield & domínios
├── databricks.yml                  # Bundle DABs Serverless (targets dev/prod)
├── resources/                      # Definições declarativas de SDP Pipeline e Job DQ
├── src/databricks_factory/         # Contratos YAML, transformações puras, pipeline SDP e dq_runner
├── tests/                          # Testes determinísticos L2 (Medallion + Data Quality)
└── scripts/archive-delivery.sh     # Arquivamento imutável da Fase 4
```
