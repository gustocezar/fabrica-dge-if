# DEM-006 — Rodada 5 (Parte A: Integridade de Dados, Resiliência FX, PII e `v5.3.1`)

- **Origem:** Auditoria externa `CONSERTOS-GEMINI-RODADA-5.md` (sobre `fabrica-dge-if@b4b0a8b` e `fabrica-edd-converge@2269fbe`)
- **Branch:** `fix/rodada-5-parte-a`
- **Restrições:** seguir Regra 1–6 (sem `push`/`merge`/`tag`/`deploy`/Databricks sem autorização; TDD RED→GREEN; `docs/GENIE-PARITY-PROOF.json` intacto; parar para aprovação antes do código e antes da Parte B).

## Escopo (Parte A: `A1`–`A7`)
1. **A1 — Preparar `v5.3.1` sem mover `v5.3.0`:** registrar o problema conhecido da `v5.3.0` (`StackOverflowError` na carga FX 730d já corrigido na `main`), preparar `spec_version: "5.3.1"` e textos alinhados (criar tag só com autorização após CI verde).
2. **A2 — Integridade Bronze ↔ Silver no DQ Gate:** comparar cada `order_id` na Silver com a versão válida mais recente da Bronze (`updated_at`, `status`, `currency`, `order_date`, `gross_amount`, `discount_amount`, `net_amount`), reprovando cancelamento não aplicado e valores 10x alterados, permitindo que a versão válida anterior permaneça se a mais recente foi para a quarentena.
3. **A3 — Resiliência de câmbio no orquestrador:** no `orders_medallion_orchestrator`, se a API FX falhar e `main.reference_fx.bcb_ptax_daily_rates` já possuir USD e MXN com até 7 dias, prosseguir com aviso explícito (`status: "DEGRADED_CACHED_FX"`). Sem tabela ou com taxa >7 dias, falhar. O job diário `orders_fx_ptax_sync` continua falhando para disparar alerta.
4. **A4 — Pedidos em moeda estrangeira anteriores aos 730 dias:** tratar pedidos antigos sem travar todas as execuções futuras (calcular início do histórico pela menor `order_date` em moeda estrangeira ou aplicar data de corte com contagem separada explícita — aguardando escolha do usuário).
5. **A5 — Teste independente da contagem de paridade:** `tests/test_r4_a6_parity_counts_and_brl.py` (e novo teste R5) deve contar comparações de forma independente e reprovar se comparações puladas voltarem a ser somadas; explicitar nos textos que as 28 comparações BRL locais usam taxas de demonstração em Python (não Metric View executada no Databricks).
6. **A6 — E-mail em `order_id` e telefone em `status`:** enviar `order_id` com formato de e-mail para a quarentena com ID mascarado (ajustando a conferência Bronze ↔ Silver/Quarentena para o mesmo ID mascarado) e não gravar valores fora da lista permitida em `status` na quarentena (evitando telefone em texto claro).
7. **A7 — `alert_email` exigido no bundle principal:** remover `default: ""` de `alert_email` em `databricks.yml` (ou wrapper único obrigatório) e recusar todos os domínios de exemplo (`example.com`, `example.org`, `example.net`).
