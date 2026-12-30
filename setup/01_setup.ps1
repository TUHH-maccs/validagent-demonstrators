# 01_setup.ps1 - unpack the three frameworks (pinned commits), create one Python 3.12 environment per framework,
# install the framework into it and run an import test. Writes a full log to setup\logs\.
# Run from anywhere:  powershell -ExecutionPolicy Bypass -File <repo>\setup\01_setup.ps1
# Safe to re-run: existing framework folders and environments are kept; failed steps can be repeated.
# No API key is needed and none is read.

$ErrorActionPreference = "Continue"
$Root = Split-Path -Parent $PSScriptRoot
$LogDir = Join-Path $PSScriptRoot "logs"
New-Item -ItemType Directory -Force -Path $LogDir | Out-Null
$Stamp = Get-Date -Format "yyyyMMdd_HHmmss"
$Log = Join-Path $LogDir "01_setup_$Stamp.log"
Start-Transcript -Path $Log | Out-Null

$Frameworks = @(
  @{ name = "edsl";      tar = "edsl_6ab7077.tar";      commit = "6ab7077cdf75e0b76c9ca020c3a77b3627e9e448"; files = 2108;
     test = "import edsl; print('edsl', edsl.__version__)" },
  @{ name = "sotopia";   tar = "sotopia_a0aaafb.tar";   commit = "a0aaafb440e570e5e61b7c44a44e5e417c545383"; files = 307;
     test = "import sotopia; from sotopia.database import AgentProfile, EnvironmentProfile; from sotopia.envs import ParallelSotopiaEnv; print('sotopia ok')" },
  @{ name = "concordia"; tar = "concordia_b79e63b.tar"; commit = "b79e63bdde0cce2bc67430a54f25822217abd5ce"; files = 1396;
     test = "import concordia; from concordia.prefabs.simulation import generic; from concordia.language_model import no_language_model; print('concordia ok')" }
)

# 13 symlinked doc images in EDSL cannot be created on Windows without developer mode; not needed.
$EdslExclude = @(
  "framework/docs/images/en/latest/colab_notebooks_1.png", "framework/docs/images/en/latest/colab_notebooks_2.png",
  "framework/docs/images/en/latest/coop_1.png", "framework/docs/images/en/latest/coop_2.png",
  "framework/docs/images/en/latest/coop_3.png", "framework/docs/images/en/latest/coop_4.png",
  "framework/docs/images/en/latest/coop_5.png", "framework/docs/images/en/latest/credits_1.png",
  "framework/docs/images/en/latest/credits_2.png", "framework/docs/images/en/latest/credits_3.png",
  "framework/docs/images/en/latest/surveys_1.png", "framework/docs/images/en/latest/surveys_2.png",
  "framework/docs/images/en/latest/token_usage.png"
)

$Summary = @()
function Step($fw, $what, $ok, $detail) {
  $script:Summary += [pscustomobject]@{ framework = $fw; step = $what; ok = $ok; detail = $detail }
  $mark = if ($ok) { "OK  " } else { "FAIL" }
  Write-Host "[$mark] $fw - $what $detail"
}

# 0 tools
Write-Host "== tools"
$uv = Get-Command uv -ErrorAction SilentlyContinue
if (-not $uv) { Write-Host "uv not found. Install it first (see setup\README.md), open a new PowerShell, run again."; Stop-Transcript | Out-Null; exit 1 }
uv --version
tar --version
uv python install 3.12
$py = (uv python find 3.12)
Write-Host "python 3.12: $py"
if (-not $py) { Write-Host "Python 3.12 not available via uv."; Stop-Transcript | Out-Null; exit 1 }

foreach ($f in $Frameworks) {
  $name = $f.name
  $dir = Join-Path $Root $name
  $fwDir = Join-Path $dir "framework"
  $venv = Join-Path $dir ".venv"
  $vpy = Join-Path $venv "Scripts\python.exe"
  Write-Host ""
  Write-Host "================ $name ================"
  New-Item -ItemType Directory -Force -Path $dir | Out-Null

  # 1 unpack
  if (-not (Test-Path $fwDir)) {
    $tarPath = Join-Path $Root "_import\$($f.tar)"
    if (-not (Test-Path $tarPath)) { Step $name "unpack" $false "missing $tarPath"; continue }
    $tarArgs = @()
    if ($name -eq "edsl") { foreach ($e in $EdslExclude) { $tarArgs += @("--exclude", $e) } }
    $tarArgs += @("-xf", $tarPath, "-C", $dir)
    & tar @tarArgs
    if ($LASTEXITCODE -ne 0) { Step $name "unpack" $false "tar exit $LASTEXITCODE" } else { Step $name "unpack" $true "" }
  } else { Step $name "unpack" $true "(already present, kept)" }

  $n = (Get-ChildItem -Path $fwDir -Recurse -File -Force -ErrorAction SilentlyContinue |
        Where-Object { $_.FullName -notmatch "\\(build|[^\\]+\.egg-info)\\" }).Count
  $expected = $f.files
  Step $name "file count" ($n -eq $expected) "found $n, expected $expected"

  # 2 environment
  if (-not (Test-Path $vpy)) {
    uv venv --python 3.12 $venv
    Step $name "venv" ($LASTEXITCODE -eq 0) $venv
  } else { Step $name "venv" $true "(already present, kept)" }

  # 3 install framework (non-editable, from the unpacked folder)
  if ($name -eq "sotopia") { $env:SOTOPIA_STORAGE_BACKEND = "local" }
  uv pip install --python $vpy $fwDir
  Step $name "install" ($LASTEXITCODE -eq 0) ""

  # 4 import test
  & $vpy -c $f.test
  Step $name "import test" ($LASTEXITCODE -eq 0) ""

  # 5 VS Code: point this folder to its own environment
  $vsDir = Join-Path $dir ".vscode"
  New-Item -ItemType Directory -Force -Path $vsDir | Out-Null
  $vsSettings = '{ "python.defaultInterpreterPath": "${workspaceFolder}/.venv/Scripts/python.exe", "python.terminal.activateEnvironment": true }'
  if (-not (Test-Path (Join-Path $vsDir "settings.json"))) { $vsSettings | Out-File -Encoding ascii (Join-Path $vsDir "settings.json") }

  # 6 lock file
  uv pip freeze --python $vpy | Out-File -Encoding utf8 (Join-Path $dir "requirements.lock")
  Step $name "lock file" ($LASTEXITCODE -eq 0) "$name\requirements.lock"
  & $vpy --version
}

Write-Host ""
Write-Host "================ SUMMARY ================"
$Summary | Format-Table -AutoSize | Out-String -Width 200 | Write-Host
$Summary | ConvertTo-Json | Out-File -Encoding utf8 (Join-Path $LogDir "01_setup_summary.json")
Stop-Transcript | Out-Null
Write-Host "Log: $Log"
