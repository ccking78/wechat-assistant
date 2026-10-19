param([string]$NodeDirectory = 'E:\node.js')
$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
$sourceRoot = Join-Path $projectRoot 'bridge\wechaty'
$targetRoot = 'F:\ChatGPT\work\wechat-assistant\bot\wechaty'
$npmPath = Join-Path $NodeDirectory 'npm.cmd'
if (-not (Test-Path -LiteralPath $npmPath)) { throw '未找到 Node.js npm；请提供 NodeDirectory。' }
New-Item -ItemType Directory -Force -Path $targetRoot | Out-Null
foreach ($name in @('package.json','package-lock.json','worker.mjs')) {
    $sourcePath = Join-Path $sourceRoot $name
    if (Test-Path -LiteralPath $sourcePath) { Copy-Item -LiteralPath $sourcePath -Destination (Join-Path $targetRoot $name) }
}
$env:npm_config_cache = 'F:\ChatGPT\work\wechat-assistant\bot\npm-cache'
$env:PATH = "$NodeDirectory;$env:PATH"
Push-Location -LiteralPath $targetRoot
try {
    if (Test-Path -LiteralPath (Join-Path $targetRoot 'package-lock.json')) {
        & $npmPath ci --ignore-scripts --no-audit --no-fund --registry=https://registry.npmjs.org
    } else {
        & $npmPath install --ignore-scripts --no-audit --no-fund --registry=https://registry.npmjs.org
    }
    if ($LASTEXITCODE) { throw '免费群机器人依赖安装失败。' }
} finally { Pop-Location }
Write-Output '依赖已安装。不会自动登录或发送；请从群机器人页面发起连接。'
