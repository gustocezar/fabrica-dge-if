# DEM-023 — Central Unificada de Apresentações, Fluxograma Agêntico Animado (DE/DA/AI/FDE), README Moderno e Polimento Visual v5.6.1

## Contexto e Pedido do Usuário

1. Mapear e documentar **todos os 12 entregáveis finais** que o framework entrega (além de Power BI, HTML, React, Genie, App e pipelines de dados: contratos/DQ, UC Metric Views, Ontologia, DABs/FinOps, CI/Docker/Segurança, Relatórios Semanais e Central Unificada de Apresentações).
2. Adicionar no `README.md` e nas apresentações um **fluxograma agêntico moderno, sofisticado e animado** mostrando as integrações entre layers, módulos e skills: o que fazem, melhor momento para usar, saída esperada e como passar para o próximo gate — voltado para **Engenheiro de Dados (DE)**, **Analista de Dados / BI (DA)**, **Engenheiro de IA (AI Eng)** e **FDE (Forward Deployed Engineer)**.
3. Unificar as apresentações em uma **Central Única (`00-central-apresentacoes.html` / `apresentacoes/index.html`)** com índice central interativo que navega para todas as apresentações específicas (Decks 01 a 06 + Demo HTML), além de criar o novo **Deck 06 (`06-entregaveis-fluxo-agentico-personas.html`)** com catálogo de entregáveis, fluxograma animado interativo e guia por persona.
4. Atualizar o `README.md` com resumo executivo, fluxograma moderno animado (`assets/macro-flow-agentic.svg` + Mermaid), tabela de layers/skills/gates/personas e índice clicável para os principais arquivos e apresentações.
5. Corrigir as 4 sobras visuais capturadas na auditoria ao vivo do Databricks App `dev`:
   - Cabeçalho do `/bi/` (`DATA SHOW PEDIDOS & FINANÇAS` e `5 visões analíticas`);
   - Sobreposição do rótulo inferior no Gauge (`Margem Líquida (sem meta configurada)`);
   - Versão `v5.6.1` na barra lateral/título do Portal e remoção dos textos residuais de seguros / `Gauge 88%` no Passo 2 → Modo C, expondo também a nova Central Unificada de Apresentações no Portal.
6. Atualizar Git (PR + CI `2/2` GREEN + merge) e fazer a carga/redeploy do Portal App no Databricks `dev` (`dbx-workshop`).
