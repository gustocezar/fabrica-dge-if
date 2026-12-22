# Créditos, Atribuições & Bibliografia Técnica

Esta Fábrica Agêntica de Dados integra, adapta e orquestra ferramentas e metodologias open-source (todas sob licença **MIT**). Todos os créditos conceituais e de autoria dos componentes originais pertencem aos seus respectivos autores e mantenedores:

## 1. Ecossistema DGE-IF & Automação para Agentes — Rafael Oliveira (`rafaelolsr`)
| Projeto | Repositório | Licença | Contribuição nesta Fábrica |
| :--- | :--- | :---: | :--- |
| **Delivery Graph Engineering (DGE)** | https://github.com/rafaelolsr/delivery-graph | MIT | Grafo canônico `graph.json`, maestro `/dge-deliver` (Gates 1–2), provas físicas em disco, `/dge-compound`, `/dge-review`, viewer offline e adaptador `ado.json`. |
| **Intentwise** | https://github.com/rafaelolsr/intentwise | MIT | Contratos de entrega (`intentwise/v0.4`), fronteira de decisão humana, preflight semântico, `validate_contract.py` e fluxo direto de Work Item ADO. |
| **Whyloom** | https://github.com/rafaelolsr/whyloom | MIT | Grafo determinístico de código e rationale (`context`, `impact`, `onboard`, `propose`, `reflect`, `accept`, `validate`, `map` e Git hooks). |
| **Copilot Collection** | https://github.com/rafaelolsr/copilot-collection | MIT | Especialistas de domínio (Azure DevOps, Python, Observability, Fabric, Power BI, Eval), skills (`/ultrathink`, `/code-review`, `/simplify`, `/explore`, `/azure-devops-task`), instructions e hooks (`secrets-scanner`, `kb-staleness-warning`). |
| **Archflow** | https://github.com/rafaelolsr/archflow | MIT | Geração de diagramas HTML animados autocontidos, apresentações *scroll-snap* e layout/walkthrough Medallion ETL. |
| **AgentDash** | https://github.com/rafaelolsr/agentdash | MIT | Painel TUI somente leitura para monitorar sessões simultâneas em `git worktrees` e detectar colisões de arquivo antes do merge. |
| **Getting Started with GitHub Copilot** | https://github.com/rafaelolsr/skills-getting-started-with-github-copilot | MIT | Material didático introdutório de onboarding para GitHub Copilot (baseado em GitHub Skills). |

## 2. Ecossistema EDD (Eval-Driven Development) & Handoff — Luan Moreno M. Maciel (`luanmorenommaciel`) & Augusto Cezar (`gustocezar`)
| Projeto | Repositório | Licença | Contribuição nesta Fábrica |
| :--- | :--- | :---: | :--- |
| **Brief-Spec** | https://github.com/luanmorenommaciel/brief-spec | MIT | Contrato de handoff humano (`Outcome Brief`, `Session Checkpoint Orient/Teach/Spoken`), validador `[direct/pass]`, exportações verificadas e notificações Slack/Teams/Webhook. |
| **Seamwise** | https://github.com/luanmorenommaciel/seamwise | MIT | Compilador de decomposição arquitetural em swimlanes, seams e manifesto `TaskPlan/v1`. |
| **Converge** | https://github.com/gustocezar/converge | MIT | Descida em 9 passes com Revisão Adversarial Multi-Modelo (`THE BARRIER`), runtime contracts e o **Converge Cockpit Oficial** (`apps/cockpit/`). |
| **Task-Spec** | https://github.com/gustocezar/task-spec | MIT | Contratos atômicos selados com `HMAC v2`, controle de blast radius (`Do-Not-Touch`), rastreabilidade `B-N ↔ Eval` (`DOD=COMPLETE`) e Format v4 (*Hidden Holdouts* & *Eval Discrimination Audit*). |

## 3. Onboarding Visual & Domínio de Negócio — KnowifyLab (`Yuxiang Lin / Infinite Universe, Inc.`)
| Projeto | Repositório | Licença | Contribuição nesta Fábrica |
| :--- | :--- | :---: | :--- |
| **Understand-Anything** | https://github.com/KnowifyLab/Understand-Anything | MIT | Pipeline híbrido Tree-sitter + LLM para onboarding Brownfield, tours guiados, visão de domínio de negócio (`/understand-domain`) e UI adaptativa por persona. |

## 4. Documentação de Plataforma & Padrões Databricks / DevOps / FinOps
* **Databricks Declarative Automation Bundles (DABs):** https://docs.databricks.com/dev-tools/bundles/
* **Databricks Spark Declarative Pipelines (SDP) & Serverless Compute:** https://docs.databricks.com/aws/en/dlt/
* **Databricks System Tables & FinOps (`system.billing.usage`):** https://docs.databricks.com/aws/en/admin/system-tables/billing
* **Playbook Operacional DGE-IF:** referência metodológica que inspirou a integração das 4 fases, regras de sobrescrita do Archflow e versionamento rígido de entregáveis.
