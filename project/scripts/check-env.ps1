<#
.SYNOPSIS
    公司权限管理系统 - 环境依赖检查脚本
.DESCRIPTION
    检查本机是否具备开发所需的工具链：Python / Node.js / Docker / Git / MySQL(可选) / Redis(可选)
    并输出版本信息与缺失项提示。
.EXAMPLE
    .\scripts\check-env.ps1
#>

[CmdletBinding()]
param()

# 退出码：0 全部满足，1 存在缺失
$exitCode = 0

function Write-Section($title) {
    Write-Host ""
    Write-Host "==========================================" -ForegroundColor Cyan
    Write-Host "  $title" -ForegroundColor Cyan
    Write-Host "==========================================" -ForegroundColor Cyan
}

function Test-Command {
    param(
        [string]$Name,
        [string]$DisplayName,
        [version]$MinVersion,
        [scriptblock]$VersionExtractor
    )
    $cmd = Get-Command $Name -ErrorAction SilentlyContinue
    if (-not $cmd) {
        Write-Host "  [缺失] $DisplayName 未安装" -ForegroundColor Red
        Write-Host "         请参考 docs/08-development.md 安装" -ForegroundColor Yellow
        return $false
    }
    try {
        $rawVersion = & $Name --version 2>&1 | Select-Object -First 1
        $version = if ($VersionExtractor) { & $VersionExtractor $rawVersion } else { $rawVersion.ToString().Trim() }
        Write-Host "  [OK]   $DisplayName : $version" -ForegroundColor Green
        if ($MinVersion -and $version -is [version] -and $version -lt $MinVersion) {
            Write-Host "         警告: 版本低于推荐 $MinVersion" -ForegroundColor Yellow
        }
    } catch {
        Write-Host "  [OK]   $DisplayName 已安装（版本解析失败: $_）" -ForegroundColor Green
    }
    return $true
}

Write-Host "公司权限管理系统 - 环境依赖检查" -ForegroundColor White
Write-Host "检查时间: $(Get-Date -Format 'yyyy-MM-dd HH:mm:ss')"

# ===== 核心工具 =====
Write-Section "核心工具链"
$ok = $true
$ok = (Test-Command "python" "Python" "3.11.0" { param($v) [version]($v -replace '[^0-9.]','' -split '\.' | Select-Object -First 3) -join '.' }) -and $ok
$ok = (Test-Command "node" "Node.js" "18.0.0" { param($v) [version]($v -replace 'v','') }) -and $ok
$ok = (Test-Command "npm" "npm" $null $null) -and $ok
$ok = (Test-Command "git" "Git" $null $null) -and $ok

# ===== Docker =====
Write-Section "Docker（部署用，可选）"
$dockerOk = Get-Command docker -ErrorAction SilentlyContinue
if ($dockerOk) {
    $dockerVer = docker --version 2>&1
    Write-Host "  [OK]   Docker : $dockerVer" -ForegroundColor Green
    $composeOk = docker compose version 2>&1
    if ($LASTEXITCODE -eq 0) {
        Write-Host "  [OK]   Docker Compose v2 已就绪" -ForegroundColor Green
    } else {
        Write-Host "  [警告] 建议升级到 Docker Compose v2" -ForegroundColor Yellow
    }
} else {
    Write-Host "  [缺失] Docker 未安装（部署时需要）" -ForegroundColor Yellow
    Write-Host "         安装: https://docs.docker.com/desktop/windows/" -ForegroundColor Yellow
}

# ===== Python 虚拟环境检测 =====
Write-Section "Python 虚拟环境"
$venvPath = Join-Path $PSScriptRoot "..\backend\.venv"
if (Test-Path $venvPath) {
    Write-Host "  [OK]   后端虚拟环境已存在: $venvPath" -ForegroundColor Green
} else {
    Write-Host "  [提示] 后端虚拟环境未创建，请运行 scripts/windows/init-project.ps1" -ForegroundColor Yellow
}

# ===== 前端依赖检测 =====
Write-Section "前端依赖"
$nodeModulesPath = Join-Path $PSScriptRoot "..\frontend\node_modules"
if (Test-Path $nodeModulesPath) {
    Write-Host "  [OK]   前端依赖已安装" -ForegroundColor Green
} else {
    Write-Host "  [提示] 前端依赖未安装，请运行 scripts/windows/init-project.ps1" -ForegroundColor Yellow
}

# ===== 环境变量配置检测 =====
Write-Section "环境变量配置"
$envFiles = @(
    @{ Path = "..\backend\.env"; Name = "后端" },
    @{ Path = "..\deploy\.env"; Name = "部署" }
)
foreach ($env in $envFiles) {
    $fullPath = Join-Path $PSScriptRoot $env.Path
    if (Test-Path $fullPath) {
        Write-Host "  [OK]   $($env.Name) .env 已配置: $fullPath" -ForegroundColor Green
    } else {
        Write-Host "  [提示] $($env.Name) .env 未创建，请从 .env.example 复制" -ForegroundColor Yellow
    }
}

# ===== 总结 =====
Write-Section "检查总结"
if ($ok) {
    Write-Host "  核心工具链检查完成，可进入开发模式" -ForegroundColor Green
} else {
    Write-Host "  存在缺失项，请先安装对应工具" -ForegroundColor Red
    $exitCode = 1
}

Write-Host ""
Write-Host "下一步操作:" -ForegroundColor Cyan
Write-Host "  1. 运行 scripts/windows/init-project.ps1 初始化项目" -ForegroundColor White
Write-Host "  2. 运行 scripts/windows/start-backend.ps1 启动后端" -ForegroundColor White
Write-Host "  3. 运行 scripts/windows/start-frontend.ps1 启动前端" -ForegroundColor White
Write-Host ""

exit $exitCode
