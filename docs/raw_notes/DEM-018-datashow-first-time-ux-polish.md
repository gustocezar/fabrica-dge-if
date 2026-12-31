# DEM-018 — Polimento de Usabilidade para Usuário Novo no Painel & Data Show

Data: 2026-12-31
Origem: Auditoria de usabilidade ponta a ponta como usuário novo (`http://127.0.0.1:4189/`, viewport 1280×800 e 390×844, temas Claro/Escuro, todos os 6 modelos Data Show e fluxos de erro/estado vazio).

## Fricções detectadas e correções aprovadas
1. **Above-the-fold (1280×800):** Data Show inicia recolhido em modo compacto com seletor rápido de todos os 6 modelos + dica rápida dispensável, deixando KPIs e gráficos imediatamente visíveis na primeira dobra.
2. **Estado vazio global (`MX` + `2025`):** exibido imediatamente acima do Data Show para feedback instantâneo sem precisar rolar a página.
3. **Filtros incompatíveis no Data Show (`Seguros & Atuarial` + `Simples`):** estado vazio dedicado com botão `"Limpar filtros do Data Show"`.
4. **Roteamento agêntico & rolagem:** aviso claro em envio vazio e em fallback genérico, botão limpar (`×`) no campo de busca e rolagem suave até o palco analítico ao trocar de modelo pela vitrine expandida.
5. **Linguagem de negócio & feedback:** redução de jargão técnico na superfície executiva (mantendo detalhes técnicos em `Auditoria, Linhagem & Compliance`), eliminação de texto duplicado no banner de demonstração, botão `"Exportar CSV"`, feedback confiável em `"Copiar SQL"` (com fallback sem `navigator.clipboard`) e dica explícita + suporte de teclado nos KPIs clicáveis.
6. **Tabela filtrada, contraste Tema Claro & acessibilidade:** `CountryMatrixTable` calcula o total com base nas linhas filtradas (`Total filtrado`), `.ds-cmp-badge` e `.sql-box` adaptam contraste ao Tema Claro, e `EChartCanvas` expõe `role="img"` + `aria-label`.
