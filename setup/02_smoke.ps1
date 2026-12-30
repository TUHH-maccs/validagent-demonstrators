# 02_smoke.ps1 - run the three smoke tests without a language model (status: tool, 11.12.2026).
# Each test uses its framework's own environment and writes to runs\smoke\<framework>\<timestamp>\.
# Run from anywhere:  powershell -ExecutionPolicy Bypass -File <repo>\setup\02_smoke.ps1
# No API key is needed and none is read.

$Root = Split-Path -Parent $PSScriptRoot
$LogDir = Join-Path $PSScriptRoot "logs"
New-Item -ItemType Directory -Force -Path $LogDir | Out-Null
$Log = Join-Path $LogDir ("02_smoke_" + (Get-Date -Format "yyyyMMdd_HHmmss") + ".log")
Start-Transcript -Path $Log | Out-Null
Set-Location $Root
$env:PYTHONIOENCODING = "utf-8"

foreach ($fw in @("edsl", "sotopia", "concordia")) {
  Write-Host ""
  Write-Host "================ $fw ================"
  $py = Join-Path $Root "$fw\.venv\Scripts\python.exe"
  $script = Join-Path $Root "$fw\smoke\smoke_dry.py"
  & $py $script 2>&1 | ForEach-Object { "$_" } | Write-Host
  Write-Host "exit code: $LASTEXITCODE"
}

Stop-Transcript | Out-Null
Write-Host "Log: $Log"
