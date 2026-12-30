<#
.SYNOPSIS
  Runner local 1-clique para Windows Corporativo quando o Copilot/VS Code está sem shell (erro BaseContainer).
.DESCRIPTION
  Executa os gates locais (Spec, Privacidade/MIT, Ruff e Pytest) no PowerShell do usuário e grava toda a saída
  em .tmp-last-run.log (ignorado pelo .gitignore) para que o agente de IA leia o resultado diretamente do disco.
.EXAMPLE
  powershell -ExecutionPolicy Bypass -File scripts\run-local-gates.ps1
  powershell -ExecutionPolicy Bypass -File scripts\run-local-gates.ps1 -PytestArgs "tests/test_privacy_sanitization.py"
#>
param(
    [string]$PytestArgs = "",
    [string]$LogFile = ".tmp-last-run.log"
)

$ErrorActionPreference = "Continue"
$env:PYTHONPATH = "src"

$venvPy = ".\.venv\Scripts\python.exe"
if (-not (Test-Path $venvPy)) {
    $venvPy = "python"
}
$venvRuff = ".\.venv\Scripts\ruff.exe"

$timestamp = (Get-Date).ToString("yyyy-MM-dd HH:mm:ss zzz")
"=== Fabrica Agentica — Local Gates Run ($timestamp) ===" | Out-File -FilePath $LogFile -Encoding utf8

function Invoke-GateStep {
    param([string]$Title, [scriptblock]$Action)
    "" | Tee-Object -FilePath $LogFile -Append
    "--- [$Title] ---" | Tee-Object -FilePath $LogFile -Append
    & $Action 2>&1 | Tee-Object -FilePath $LogFile -Append
    return $LASTEXITCODE
}

$failed = 0

$rc = Invoke-GateStep "1/4 Factory Spec Gate" { & $venvPy scripts\validate-factory-spec.py }
if ($rc -ne 0) { $failed++ }

$rc = Invoke-GateStep "2/4 Privacy & MIT License Gate" { & $venvPy -m pytest -q tests/test_privacy_sanitization.py }
if ($rc -ne 0) { $failed++ }

if (Test-Path $venvRuff) {
    $rc = Invoke-GateStep "3/4 Ruff Lint" { & $venvRuff check src tests }
    if ($rc -ne 0) { $failed++ }
} else {
    "--- [3/4 Ruff Lint] --- (ruff não instalado no .venv; será validado no GitHub Actions)" | Tee-Object -FilePath $LogFile -Append
}

if ([string]::IsNullOrWhiteSpace($PytestArgs)) {
    $rc = Invoke-GateStep "4/4 Full Pytest Suite" { & $venvPy -m pytest -q }
} else {
    $rc = Invoke-GateStep "4/4 Targeted Pytest ($PytestArgs)" { & $venvPy -m pytest -q $PytestArgs }
}
if ($rc -ne 0) { $failed++ }

"" | Tee-Object -FilePath $LogFile -Append
if ($failed -eq 0) {
    "RESULT: PASS (0 failed gates). Log salvo em $LogFile." | Tee-Object -FilePath $LogFile -Append
    Write-Host ""
    Write-Host "Dica Copilot sem shell: diga ao agente 'Leia .tmp-last-run.log e prossiga'." -ForegroundColor Green
    exit 0
} else {
    "RESULT: FAIL ($failed gate(s) com erro). Log salvo em $LogFile." | Tee-Object -FilePath $LogFile -Append
    Write-Host ""
    Write-Host "Dica Copilot sem shell: diga ao agente 'Leia .tmp-last-run.log e corrija as falhas'." -ForegroundColor Yellow
    exit 1
}
