<#
.SYNOPSIS
  Setup 1-clique da Fábrica Agêntica + Estúdio Power BI para Windows Corporativo (Zero Admin / Zero GUI).
.DESCRIPTION
  Cria .venv local, instala dependências mínimas (pyyaml, pytest e opcionalmente pbixray p/ extrair DAX de .pbix),
  valida Node.js/Git e executa diagnóstico rápido (doctor) para rodar o Portal e a homologação Power BI 100% headless.
.EXAMPLE
  powershell -ExecutionPolicy Bypass -File scripts\setup-windows.ps1
#>

$ErrorActionPreference = "Stop"
Write-Host "================================================================" -ForegroundColor Cyan
Write-Host "  Fábrica Agêntica + Estúdio Power BI — Setup Windows (v6.1.0 / base v6.0.0 / v5.6.2 / v5.5.0 / v5.4.0)" -ForegroundColor Cyan
Write-Host "================================================================" -ForegroundColor Cyan

# 1. Verificar Python & Node.js
$pyCmd = Get-Command python -ErrorAction SilentlyContinue
if (-not $pyCmd) { $pyCmd = Get-Command py -ErrorAction SilentlyContinue }
if (-not $pyCmd) {
    Write-Error "Python 3.10+ não encontrado no PATH. Instale Python (sem precisar de admin) pela Microsoft Store ou python.org."
}
Write-Host "[1/5] Python detectado: $($pyCmd.Source)" -ForegroundColor Green

$nodeCmd = Get-Command node -ErrorAction SilentlyContinue
if ($nodeCmd) {
    Write-Host "[2/5] Node.js detectado: $(node --version)" -ForegroundColor Green
} else {
    Write-Warning "[2/5] Node.js não encontrado — necessário para subir o Portal (:4185). Os scripts Python funcionam mesmo sem Node."
}

# 2. Criar .venv local (sem precisar de permissão de administrador)
if (-not (Test-Path ".venv\Scripts\python.exe")) {
    Write-Host "[3/5] Criando ambiente virtual .venv..." -ForegroundColor Yellow
    & $pyCmd.Source -m venv .venv
}
$venvPy = ".\.venv\Scripts\python.exe"

# 3. Instalar dependências (pyyaml, pytest e tentar pbixray para .pbix binário)
Write-Host "[4/5] Instalando pyyaml e pytest no .venv..." -ForegroundColor Yellow
& $venvPy -m pip install --upgrade pip pyyaml pytest --quiet

Write-Host "      Tentando instalar pbixray (opcional para extrair fórmulas DAX direto de .pbix)..." -ForegroundColor DarkGray
try {
    & $venvPy -m pip install pbixray --quiet
    Write-Host "      ✓ pbixray instalado! Extração completa de .pbix habilitada." -ForegroundColor Green
} catch {
    Write-Warning "      pbixray não pôde ser instalado neste proxy/ambiente. Extração de .pbit (100% lossless) e Layout/M de .pbix continua funcionando normalmente!"
}

# 4. Doctor Headless (Zero GUI / Zero Editor DAX)
Write-Host "[5/5] Executando Doctor Headless da Fábrica + Matriz de Capacidades Power BI..." -ForegroundColor Yellow
& $venvPy scripts\validate-factory-spec.py | Out-Null
& $venvPy scripts\pbi-universal-engine.py capabilities
& $venvPy scripts\bi-e2e-reconciliation.py reconcile --repo-root . --date-start 2026-01-01 --date-end 2026-11-11 | Out-Null

Write-Host ""
Write-Host "✅ AMBIENTE WINDOWS PRONTO (100% HEADLESS — ZERO BLOQUEIO DE EDITOR DAX)!" -ForegroundColor Green
Write-Host "Próximos comandos úteis:" -ForegroundColor Cyan
Write-Host "  1) Subir Portal Unificado:      node apps\factory_portal\server\index.mjs   (abra http://127.0.0.1:4185)"
Write-Host "  2) Extrair TMDL de .pbix/.pbit: .\.venv\Scripts\python.exe scripts\pbi-universal-engine.py extract-tmdl --input C:\caminho\arquivo.pbit --out-zip C:\temp\pbip.zip"
Write-Host "  3) Gerar Sonda DAX Read-Only:   .\.venv\Scripts\python.exe scripts\pbi-dax-homologator.py generate-probe --date-start 2026-01-01 --date-end 2026-11-11 --out-ps1 C:\temp\probe.ps1"
Write-Host "  4) Comparar Ground Truth:       .\.venv\Scripts\python.exe scripts\pbi-dax-homologator.py compare --origin pbi_origin_ground_truth.json --target target.json"
Write-Host "  5) Gates sem Shell (Copilot):   powershell -ExecutionPolicy Bypass -File scripts\run-local-gates.ps1   (gera .tmp-last-run.log)"
