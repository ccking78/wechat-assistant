param([int]$Port = 8765)
$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
$runtimeRoot = 'F:\ChatGPT\work\wechat-assistant'
$pythonPath = Join-Path $runtimeRoot 'venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $pythonPath)) { throw '请先按 docs/phase-1.md 安装独立运行环境。' }
$env:WECHAT_ASSISTANT_HOME = $runtimeRoot
Set-Location -LiteralPath $projectRoot
& $pythonPath -m wechat_assistant --port $Port
exit $LASTEXITCODE
