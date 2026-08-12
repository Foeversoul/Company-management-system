<#
.SYNOPSIS
    公司权限管理系统 - 启动前端开发服务
.DESCRIPTION
    启动 Vite 开发服务器（热重载）
    访问地址: http://localhost:5173
.EXAMPLE
    .\scripts\windows\start-frontend.ps1
#>

[CmdletBinding()]
param(
    [int]$Port = 5173
)

$ErrorActionPreference = "Stop"
$projectRoot = Resolve-Path (Join-Path $PSScriptRoot "..\..")
$frontendPath = Join-Path $projectRoot "frontend"

Write-Host "==========================================" -ForegroundColor Cyan
Write-Host "  启动前端服务 (Vue3 + Vite)" -ForegroundColor Cyan
Write-Host "==========================================" -ForegroundColor Cyan

# 检查 node_modules
$nodeModulesPath = Join-Path $frontendPath "node_modules"
if (-not (Test-Path $nodeModulesPath)) {
    Write-Host "[错误] 前端依赖未安装，请先运行 scripts/windows/init-project.ps1" -ForegroundColor Red
    exit 1
}

Write-Host "项目目录: $frontendPath" -ForegroundColor White
Write-Host "访问地址: http://localhost:$Port" -ForegroundColor White
Write-Host "按 Ctrl+C 停止服务" -ForegroundColor DarkGray
Write-Host ""

Push-Location $frontendPath
try {
    # 通过环境变量指定端口（Vite 5 支持 --port 参数，这里两种方式兼容）
    $env:PORT = $Port
    npm run dev -- --port $Port
} finally {
    Pop-Location
}
