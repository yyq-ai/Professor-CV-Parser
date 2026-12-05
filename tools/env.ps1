# tools/env.ps1 —— 把项目内 Node 加进当前 PowerShell 会话的 PATH
#
# 用法：
#   . .\tools\env.ps1
#   node -v; npm -v
#
# 只在当前会话有效，不修改系统环境变量。

$cvRoot = Split-Path -Parent $PSScriptRoot
$cvNode = Join-Path $cvRoot '.tools\node'

if (-not (Test-Path (Join-Path $cvNode 'node.exe'))) {
    Write-Error "找不到 $cvNode\node.exe，请确认便携版 Node 已解压到 .tools\node"
    return
}

$env:PATH = "$cvNode;$env:PATH"
# 缓存留在工作区内，避免沙箱拒绝写 AppData\Local\npm-cache
$env:npm_config_cache = Join-Path (Join-Path $cvRoot '.tools') 'npm-cache'

Write-Host "Node $(& (Join-Path $cvNode 'node.exe') -v) / npm $(& (Join-Path $cvNode 'npm.cmd') -v)"
