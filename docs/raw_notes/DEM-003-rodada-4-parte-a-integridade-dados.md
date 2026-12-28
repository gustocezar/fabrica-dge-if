# DEM-003 — Rodada 4 (Parte A): Integridade de Dados, Câmbio, Paridade e Alertas

- **Origem:** Auditoria externa `CONSERTOS-GEMINI-RODADA-4.md` (revisão sobre `v5.2.0`)
- **Escopo desta demanda (Parte A — corrigir primeiro):** Itens `A1` a `A7`
- **Restrições explícitas:**
  - Trabalhar em branch nova (`fix/rodada-4-parte-a`), sem `push`, `merge`, `tag`, `deploy` nem execução no Databricks sem autorização explícita.
  - Registrar demanda, contrato Intentwise, requisitos e nós **antes** de escrever qualquer linha de código, parando para aprovação humana (Gate 1 / Gate 2).
  - TDD obrigatório: escrever primeiro um teste que falhe pelo motivo descrito e depois corrigir.
  - **Proibido** editar `docs/GENIE-PARITY-PROOF.json` (data ou valores).
  - **Privacidade:** nunca commitar e-mail pessoal ou credenciais/IDs reais de workspace no Git.

## Itens de Negócio / Auditoria (Parte A)

1. **A1 — Conferência de valores em reais no DQ Gate (`dq_runner.py`):**
   - Conferir `*_brl = valor nativo * fx_rate_to_brl` em `gold_orders_daily`.
   - Conferir a taxa (`fx_rate_to_brl`) e a data (`fx_rate_date`) contra `bcb_ptax_daily_rates`.
   - Reprovar qualquer linha sem taxa/valor em BRL (incluindo pedidos em USD sem cotação, taxa alterada para `0.3` ou `net_revenue_brl * 10`).
2. **A2 — Completude Bronze → Silver + Quarentena (`dq_runner.py`):**
   - Garantir que todo `order_id` distinto presente na Bronze exista na Silver ou na Quarentena (detectando perda silenciosa de pedidos antes da Silver).
   - Tratar separadamente registros da Bronze sem `order_id` (nulo/vazio), garantindo que estejam contabilizados na Quarentena.
3. **A3 — Idade máxima da cotação no join da Gold (`orders_sdp.py` / `build_gold_orders_daily`):**
   - Aplicar o limite máximo de idade de cotação (padrão `7` dias) diretamente no join *as-of* de `build_gold_orders_daily` (`datediff(order_date, rate_date) <= max_fx_age_days`).
   - Acima do limite, manter taxa/valores em BRL como `NULL` (deixando o DQ Gate reprovar).
4. **A4 — Encadeamento de Câmbio antes do Pipeline (`resources/orders_quality_job.job.yml`):**
   - Executar a sincronização de câmbio (`bcb_ptax_sync.py`) antes da task do pipeline SDP no mesmo job `orders_medallion_orchestrator`, evitando falha em ambientes novos (`hml`/`prod`).
5. **A5 — Endurecimento de datas e mascaramento de PII em entradas (`orders_sdp.py` e `orders_medallion.py`):**
   - Exigir formato ISO completo em `updated_at` (rejeitar `"12:30"`, `"2026"` tanto em Spark quanto em Python).
   - Aplicar limite de data futura em `updated_at` e `order_date` (rejeitar `"9999-12-31T00:00:00Z"` e `"2099-01-01"`).
   - Nunca copiar valores brutos recebidos para `_quarantine_reason`.
   - Mascarar textos com formato de e-mail em `status`, `currency` (quarentena) e `customer_id` (Silver e Quarentena).
6. **A6 — Contagem honesta de paridade + 4 medidas BRL (`scripts/bi-e2e-reconciliation.py` e docs/UI/slides):**
   - Contar em `comparisons_count` somente comparações efetivamente executadas (não somar itens pulados pelo bloqueio multimoneda B3).
   - Reportar comparações puladas (`skipped_comparisons_count`) separadamente.
   - Incluir as 4 medidas em BRL na paridade e atualizar textos, telas e slides com os números reais.
7. **A7 — Destinatário de alertas (`databricks.yml` / `scripts/resolve-target-config.py`):**
   - Decisão aprovada pelo usuário: exigir `alert_email` via variável/secret no deploy (`BUNDLE_VAR_alert_email` / `--var alert_email=...`), remover fallback `data-platform-alerts@example.com` efetivo em `hml`/`prod` e reprovar qualquer domínio `example.com` (ou vazio) em `hml`/`prod`, sem commitar e-mail pessoal no Git.
