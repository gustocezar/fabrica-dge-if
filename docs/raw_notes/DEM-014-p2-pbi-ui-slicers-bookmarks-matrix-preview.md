# DEM-014 — Bloco 3 (P1/P2): Fidelidade de UI HTML/React e Pré-visualização HTTP UTF-8

**Origem:** consolidação genérica dos aprendizados de campo em réplicas HTML/React de relatórios Power BI (100% genérico, zero dados, nomes de relatórios, tabelas ou caminhos de empresas reais).

**Escopo P1/P2:**
1. **P2.1 Filtros Simultâneos e Datas Editáveis (`src/databricks_factory/powerbi/interactive_filters.py`):** combinação real de múltiplos slicers sem limpar seleções anteriores, datas iniciais preservadas como padrão editável (nunca permanentes) com reset explícito e geradores HTML/React TSX correspondentes.
2. **P2.2 Bookmarks como Controles de Estado e Seletor Dinâmico de Campos (`src/databricks_factory/powerbi/bookmark_controller.py`):** renderização de bookmarks como alternadores de visibilidade/estado dentro da página original (nunca como páginas falsas), respeito a `is_hidden` e suporte a seletores dinâmicos de campo/parâmetro.
3. **P2.3 Matriz Hierárquica com Totais, Paginação >50k e Guarda de `dados.json` (`src/databricks_factory/powerbi/matrix_pagination.py`):** subtotais por nível + total geral com expandir/recolher por caminho, paginação explícita sinalizando excesso >50k linhas sem truncamento silencioso, e banner honesto quando não houver `dados.json` consultado.
4. **P2.4 Servidor HTTP Local UTF-8, Índice de Revisões por Hash e Guarda Anti-Mojibake (`src/databricks_factory/powerbi/preview_server.py` + `scripts/pbi-preview-server.py`):** bind explícito em `127.0.0.1` com cabeçalhos `charset=utf-8` e checagem de prontidão HTTP 200, índice de revisões rastreável por `source_sha256`/data/versão (zero links `file://`) e detector automatizado de mojibake UTF-8/CP1252.
