<#
.SYNOPSIS
    公司权限管理系统 - 启动后端开发服务
.DESCRIPTION
    激活后端虚拟环境并以热重载模式启动 FastAPI 服务（uvicorn --reload）
    访问地址: http://localhost:8000/docs
.EXAMPLE
    .\scripts\windows\start-backend.ps1
#>

[CmdletBinding()]
param(
    [int]$Port = 8000,
    [string]$Host_ = "0.0.0.0"
)

$ErrorActionPreference = "Stop"
$projectRoot = Resolve-Path (Join-Path $PSScriptRoot "..\..")
$backendPath = Join-Path $projectRoot "backend"
$venvPath = Join-Path $backendPath ".venv"

Write-Host "==========================================" -ForegroundColor Cyan
Write-Host "  启动后端服务 (FastAPI)" -ForegroundColor Cyan
Write-Host "==========================================" -ForegroundColor Cyan

# 检查虚拟环境
if (-not (Test-Path $venvPath)) {
    Write-Host "[错误] 后端虚拟环境不存在，请先运行 scripts/windows/init-project.ps1" -ForegroundColor Red
    exit 1
}

# 检查 .env
$envFile = Join-Path $backendPath ".env"
if (-not (Test-Path $envFile)) {
    Write-Host "[警告] backend/.env 不存在，将使用默认配置" -ForegroundColor Yellow
    Write-Host "       建议从 .env.example 复制并填入实际配置" -ForegroundColor Yellow
}

# 激活虚拟环境并启动
$pythonExe = Join-Path $venvPath "Scripts\python.exe"
if (-not (Test-Path $pythonExe)) {
    Write-Host "[错误] 虚拟环境中找不到 python.exe" -ForegroundColor Red
    exit 1
}

Write-Host "项目目录: $backendPath" -ForegroundColor White
Write-Host "访问地址: http://localhost:$Port/docs" -ForegroundColor White
Write-Host "健康检查: http://localhost:$Port/health" -ForegroundColor White
Write-Host "按 Ctrl+C 停止服务" -ForegroundColor DarkGray
Write-Host ""

Push-Location $backendPath
try {
    & $pythonExe -m uvicorn app.main:app --reload --host $Host_ --port $Port
} finally {
    Pop-Location
}
