# Trilha de Estudo — Dominando a Fábrica DGE-IF em 60 Minutos

Este roteiro foi desenhado para qualquer pessoa (técnica ou não técnica) estudar e entender como a **Fábrica Agêntica DGE-IF** funciona na prática, em ordem progressiva.

---

## Trilha 1 — Gestão, Produto & Negócio (~15 min, sem código)

1. **Leia a seção "Em 30 segundos" e veja o fluxograma animado** no [`README.md`](../../README.md).
2. **Abra a apresentação didática no navegador:** [`docs/architecture/03-funcionamento-fabrica-agentica-databricks.html`](../architecture/03-funcionamento-fabrica-agentica-databricks.html) (foco especial no **Slide 2 — Explicação sem tecniquês** e no último slide com fluxo animado).
3. **Explore o resultado real de uma entrega pronta:**
   - Contrato aprovado: [`.intentwise/completed/IW-001-medallion-orders.md`](../../.intentwise/completed/IW-001-medallion-orders.md)
   - Resumo executivo padronizado (`Outcome Brief`): [`delivery-graph/reports/DEM-001-outcome-brief.md`](../../delivery-graph/reports/DEM-001-outcome-brief.md)
   - Status semanal para gestão: [`docs/reports/weekly/`](../reports/weekly/)
4. **Navegue no Cockpit visual (`http://127.0.0.1:4175/`):** clique nas abas *Histórico & ADO*, *Status Semanal* e *Visuais Unificados*.

---

## Trilha 2 — Engenharia de Dados Databricks (~25 min)

1. **Entenda os contratos de entrada e saída entre módulos:** [`docs/ARCHITECTURE-LAYERS-IO.md`](../ARCHITECTURE-LAYERS-IO.md) e [`docs/spec/FACTORY_SPEC.md`](FACTORY_SPEC.md).
2. **Inspecione o núcleo Medallion Serverless:**
   - Contrato YAML: [`src/databricks_factory/contracts/orders_contract.yaml`](../../src/databricks_factory/contracts/orders_contract.yaml)
   - Transformações puras testáveis (L2): [`src/databricks_factory/transformations/orders_medallion.py`](../../src/databricks_factory/transformations/orders_medallion.py)
   - Pipeline Spark Declarative Pipelines (L3): [`src/databricks_factory/pipelines/orders_sdp.py`](../../src/databricks_factory/pipelines/orders_sdp.py)
   - Bundle DABs: [`databricks.yml`](../../databricks.yml) e [`resources/`](../../resources/)
3. **Execute as provas físicas localmente:**
   ```bash
   .venv/bin/python -m pytest -v
   .venv/bin/python src/databricks_factory/quality/dq_runner.py \
     --contract src/databricks_factory/contracts/orders_contract.yaml
   databricks bundle validate --strict --target dev
   ```

---

## Trilha 3 — Arquitetura, Platform Engineering, DevOps & FinOps (~20 min)

1. **Estude a especificação formal e o blueprint:** [`FACTORY_SPEC.md`](FACTORY_SPEC.md) + [`factory-blueprint.yaml`](factory-blueprint.yaml).
2. **Audite os guardrails de produção:**
   - FinOps Gate + SQL de billing: [`src/databricks_factory/finops/finops_gate.py`](../../src/databricks_factory/finops/finops_gate.py) e [`billing_queries.sql`](../../src/databricks_factory/finops/billing_queries.sql)
   - CI/CD multi-cloud: [`azure-pipelines.yml`](../../azure-pipelines.yml) e [`.github/workflows/ci-dge-if.yml`](../../.github/workflows/ci-dge-if.yml)
   - Proteção anti-sobrescrita do Archflow: [`scripts/validate-archflow-versioning.py`](../../scripts/validate-archflow-versioning.py) e [`scripts/archive-delivery.sh`](../../scripts/archive-delivery.sh)
   - Loop de memória e aprendizado: [`scripts/onboard-existing.sh`](../../scripts/onboard-existing.sh) e [`scripts/compound-and-refresh.sh`](../../scripts/compound-and-refresh.sh)
3. **Estude os achados reais de produção do piloto:** [`docs/RELEASE-v1.0-AUDIT.md`](../RELEASE-v1.0-AUDIT.md) — mostra os 6 problemas reais encontrados no harness e como cada um foi resolvido.
4. **Confira os créditos e fontes originais para aprofundamento:** [`CREDITS.md`](../../CREDITS.md).

---

## Exercício Prático Sugerido (Laboratório)

1. Crie uma nota em `docs/raw_notes/DEM-002-customers-silver.md` pedindo uma tabela Silver de clientes com hash SHA-256 em CPF/email.
2. Consulte lições anteriores: `npx dge learnings --about "databricks dabs"`.
3. Consulte raio de impacto: `.venv/bin/whyloom impact src/databricks_factory/transformations/orders_medallion.py`.
4. Rode o validador da Spec após qualquer ajuste estrutural: `.venv/bin/python scripts/validate-factory-spec.py`.
