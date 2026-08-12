<#
.SYNOPSIS
    公司权限管理系统 - 一键初始化项目
.DESCRIPTION
    执行以下初始化操作：
    1. 创建后端 Python 虚拟环境并安装依赖
    2. 安装前端 npm 依赖
    3. 复制 .env.example 为 .env（若不存在）
    4. 提示后续操作
.EXAMPLE
    .\scripts\windows\init-project.ps1
#>

[CmdletBinding()]
param()

$ErrorActionPreference = "Stop"
$projectRoot = Resolve-Path (Join-Path $PSScriptRoot "..\..")

function Write-Step($msg) {
    Write-Host ""
    Write-Host "==> $msg" -ForegroundColor Cyan
}

function Write-Ok($msg) {
    Write-Host "    [OK] $msg" -ForegroundColor Green
}

function Write-Fail($msg) {
    Write-Host "    [失败] $msg" -ForegroundColor Red
}

Write-Host "==========================================" -ForegroundColor Cyan
Write-Host "  公司权限管理系统 - 项目初始化" -ForegroundColor Cyan
Write-Host "==========================================" -ForegroundColor Cyan
Write-Host "项目根目录: $projectRoot"

# ===== 1. 后端虚拟环境与依赖 =====
Write-Step "1/4 创建后端 Python 虚拟环境"
$backendPath = Join-Path $projectRoot "backend"
$venvPath = Join-Path $backendPath ".venv"

if (Test-Path $venvPath) {
    Write-Ok "虚拟环境已存在，跳过创建"
} else {
    try {
        Push-Location $backendPath
        python -m venv .venv
        Write-Ok "虚拟环境创建成功"
        Pop-Location
    } catch {
        Write-Fail "虚拟环境创建失败: $_"
        exit 1
    }
}

Write-Step "2/4 安装后端依赖"
$pipExe = Join-Path $venvPath "Scripts\pip.exe"
try {
    & $pipExe install --upgrade pip -r (Join-Path $backendPath "requirements.txt") -r (Join-Path $backendPath "requirements-dev.txt")
    Write-Ok "后端依赖安装完成"
} catch {
    Write-Fail "后端依赖安装失败: $_"
    exit 1
}

# ===== 2. 前端依赖 =====
Write-Step "3/4 安装前端依赖"
$frontendPath = Join-Path $projectRoot "frontend"
$nodeModulesPath = Join-Path $frontendPath "node_modules"
if (Test-Path $nodeModulesPath) {
    Write-Ok "前端依赖已存在，跳过安装（如需重装请先删除 node_modules）"
} else {
    try {
        Push-Location $frontendPath
        npm install
        Pop-Location
        Write-Ok "前端依赖安装完成"
    } catch {
        Write-Fail "前端依赖安装失败: $_"
        exit 1
    }
}

# ===== 3. 复制环境变量配置 =====
Write-Step "4/4 复制 .env 配置文件"
$envTemplates = @(
    @{ Src = "..\backend\.env.example"; Dst = "..\backend\.env"; Name = "后端" },
    @{ Src = "..\deploy\.env.example"; Dst = "..\deploy\.env"; Name = "部署" },
    @{ Src = "..\.env.example"; Dst = "..\.env"; Name = "根目录" }
)
foreach ($tpl in $envTemplates) {
    $srcPath = Join-Path $PSScriptRoot $tpl.Src
    $dstPath = Join-Path $PSScriptRoot $tpl.Dst
    if (-not (Test-Path $srcPath)) { continue }
    if (Test-Path $dstPath) {
        Write-Ok "$($tpl.Name) .env 已存在，跳过"
    } else {
        Copy-Item $srcPath $dstPath
        Write-Ok "$($tpl.Name) .env 已创建，请编辑填入实际配置"
    }
}

# ===== 完成 =====
Write-Host ""
Write-Host "==========================================" -ForegroundColor Green
Write-Host "  初始化完成！" -ForegroundColor Green
Write-Host "==========================================" -ForegroundColor Green
Write-Host ""
Write-Host "下一步操作:" -ForegroundColor Cyan
Write-Host "  1. 编辑 backend/.env 填入数据库密码与 API Key" -ForegroundColor White
Write-Host "  2. 启动基础设施: docker-compose -f deploy/docker-compose.yml up -d mysql redis chromadb" -ForegroundColor White
Write-Host "  3. 数据库迁移: cd backend && .venv\Scripts\activate && alembic upgrade head" -ForegroundColor White
Write-Host "  4. 启动后端: .\scripts\windows\start-backend.ps1" -ForegroundColor White
Write-Host "  5. 启动前端: .\scripts\windows\start-frontend.ps1" -ForegroundColor White
Write-Host ""
