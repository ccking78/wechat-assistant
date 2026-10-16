param([string]$Python = 'python')
$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
$runtimeRoot = 'F:\ChatGPT\work\wechat-assistant'
$venvPython = Join-Path $runtimeRoot 'venv\Scripts\python.exe'
$cowRoot = Join-Path $runtimeRoot 'vendor\CowAgent'
$cowCommit = 'd802eabaf63342c861f4cc369597cbb2c8f65548'
New-Item -ItemType Directory -Force -Path $runtimeRoot | Out-Null
if (-not (Test-Path -LiteralPath $venvPython)) {
    & $Python -m venv (Join-Path $runtimeRoot 'venv')
    if ($LASTEXITCODE) { throw '创建虚拟环境失败，需要 Python 3.12 或更高版本。' }
}
if (-not (Test-Path -LiteralPath $cowRoot)) {
    & git clone 'https://github.com/zhayujie/CowAgent.git' $cowRoot
    if ($LASTEXITCODE) { throw 'CowAgent 下载失败。' }
    & git -C $cowRoot checkout --detach $cowCommit
    if ($LASTEXITCODE) { throw 'CowAgent 版本切换失败。' }
}
$actualCommit = & git -C $cowRoot rev-parse HEAD
if ($actualCommit -ne $cowCommit) { throw '已有 CowAgent 版本不同，未自动覆盖。' }
& $venvPython -m pip install -r (Join-Path $projectRoot 'requirements.lock')
if ($LASTEXITCODE) { throw '依赖安装失败。' }
& $venvPython -m pip install --no-deps -e $cowRoot
if ($LASTEXITCODE) { throw 'CowAgent CLI 安装失败。' }
Write-Output '安装完成，运行 scripts/start.ps1。'
