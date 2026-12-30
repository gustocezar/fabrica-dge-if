# DEM-009 — Kit Windows Corporativo sem Shell (`BaseContainer`) e Sincronização de Maturidade (`v5.3.1`)

**Solicitação do usuário (2026-12-30):**
- Viabilizar a operação completa da fábrica no Windows corporativo mesmo quando a sandbox de terminal do agente no VS Code / Copilot falhar com erro de `BaseContainer` (sem acesso ao shell pelo agente).
- Criar `scripts/run-local-gates.ps1` (1 comando PowerShell que executa `pytest`, `ruff`, `validate-factory-spec.py` e validação de governança, gravando a saída em `.tmp-last-run.log` para leitura direta pelo Copilot).
- Atualizar `scripts/setup-windows.ps1` para `v5.3.1` (removendo banner legado `v4.4.1`) e documentar o protocolo oficial de fallback sem shell em `AGENTS.md` e `docs/USER-PLAYBOOK.md`.
- Corrigir textos defasados em `docs/USER-PLAYBOOK.md` (`FLOW-WAIVER-FILE: docs/flow-waivers/<id>.yaml` e caminhos protegidos da Rodada 5 B1) e `README.md` (contagens reais atuais de testes e status pós-DEM-008), regenerando o status semanal.
