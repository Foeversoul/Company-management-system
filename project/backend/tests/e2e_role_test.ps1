# =============================================================================
# 角色权限管理模块 E2E 集成测试
# 覆盖：角色 CRUD、boss-only 权限控制、防重名/非法编码校验、
#       权限分配与无效权限校验、权限变更实时生效（无需重新登录）、审计落库
# Run: PowerShell <this file>（项目容器需处于运行状态）
# =============================================================================
$ErrorActionPreference = 'Continue'
$base = "http://localhost:8000/api/v1"
$redisCmd = "docker exec company-redis redis-cli -a 12172523114 --no-auth-warning"
$script:pass = 0
$script:fail = 0
$stamp = [DateTimeOffset]::Now.ToUnixTimeSeconds()

function Record($name, $ok, $detail = "") {
    if ($ok) { $script:pass++ } else { $script:fail++ }
    $tag = if ($ok) { "PASS" } else { "FAIL" }
    Write-Output ("{0} | {1}{2}" -f $tag, $name, $(if ($detail) { " | $detail" } else { "" }))
}

function Reset-Limit([int]$userId) {
    Invoke-Expression "$redisCmd del rate_limit:$userId:write rate_limit:$userId:read rate_limit:$userId:chat" | Out-Null
}

function Login($username) {
    $body = @{ username = $username; password = "123456" } | ConvertTo-Json
    $r = Invoke-RestMethod -Uri "$base/auth/login" -Method Post -Body $body -ContentType "application/json; charset=utf-8"
    return $r.data.access_token
}

function Invoke-Api($uri, $method, $body = $null, $headers = $null) {
    try {
        $params = @{ Uri = $uri; Method = $method; Headers = $headers; UseBasicParsing = $true; TimeoutSec = 20 }
        if ($null -ne $body) {
            $params.ContentType = "application/json; charset=utf-8"
            $params.Body = $body
        }
        $resp = Invoke-WebRequest @params
        $json = $resp.Content | ConvertFrom-Json
        return @{ Status = [int]$resp.StatusCode; Data = $json.data; Message = $json.message }
    } catch {
        $status = if ($_.Exception.Response) { [int]$_.Exception.Response.StatusCode.value__ } else { 0 }
        return @{ Status = $status; Data = $null; Message = "" }
    }
}

Write-Output "==================== Setup: login 3 roles ===================="
$bossToken  = Login "boss"
$finToken   = Login "finance"
$empToken   = Login "employee"
$hb = @{ Authorization = "Bearer $bossToken" }
$hf = @{ Authorization = "Bearer $finToken" }
$he = @{ Authorization = "Bearer $empToken" }
Reset-Limit 1; Reset-Limit 2; Reset-Limit 3

# ==================== C5 角色权限管理模块 ====================
Write-Output "`n==================== C5 Role & Permission ===================="

# ---- R01~R04 权限控制：仅 boss 可操作 ----
$r = Invoke-Api "$base/roles" "GET" $null $he
Record "R01 employee GET /roles forbidden(403)" ($r.Status -eq 403) "HTTP $($r.Status)"

$r = Invoke-Api "$base/roles" "POST" (@{ role_code = "e2e_x$stamp"; role_name = "越权创建"; description = "" } | ConvertTo-Json) $he
Record "R02 employee POST /roles forbidden(403)" ($r.Status -eq 403) "HTTP $($r.Status)"

$r = Invoke-Api "$base/roles" "POST" (@{ role_code = "e2e_x$stamp"; role_name = "越权创建"; description = "" } | ConvertTo-Json) $hf
Record "R03 finance POST /roles forbidden(403)" ($r.Status -eq 403) "HTTP $($r.Status)"

$r = Invoke-Api "$base/roles/permissions" "GET" $null $he
Record "R04 employee 访问权限列表 forbidden(403)" ($r.Status -eq 403) "HTTP $($r.Status)"

# ---- R05 角色创建（boss）----
$code = "e2e" + $stamp
$createBody = @{ role_code = $code; role_name = "端到端测试角色"; description = "e2e 验证创建" } | ConvertTo-Json
$r = Invoke-Api "$base/roles" "POST" $createBody $hb
Record "R05 boss create role ok(200)" ($r.Status -eq 200 -and $null -ne $r.Data.id) "HTTP $($r.Status) id=$($r.Data.id)"
$newRoleId = $r.Data.id

# ---- R06~R08 数据验证：防重复 / 非法编码 ----
$r = Invoke-Api "$base/roles" "POST" $createBody $hb
Record "R06 duplicate role_code rejected(400)" ($r.Status -eq 400) "HTTP $($r.Status)"

$r = Invoke-Api "$base/roles" "POST" (@{ role_code = "e2e2$stamp"; role_name = "端到端测试角色"; description = "" } | ConvertTo-Json) $hb
Record "R07 duplicate role_name rejected(400)" ($r.Status -eq 400) "HTTP $($r.Status)"

$r = Invoke-Api "$base/roles" "POST" (@{ role_code = "Bad-Code$stamp"; role_name = "非法编码"; description = "" } | ConvertTo-Json) $hb
Record "R08 illegal role_code rejected(4xx)" ($r.Status -eq 400 -or $r.Status -eq 422) "HTTP $($r.Status)"

# ---- R09 角色修改（boss）----
$r = Invoke-Api "$base/roles/$newRoleId" "PUT" (@{ role_name = "端到端测试角色-改"; description = "e2e 修改" } | ConvertTo-Json) $hb
Record "R09 boss update role ok(200)" ($r.Status -eq 200 -and $r.Data.role_name -eq "端到端测试角色-改") "HTTP $($r.Status)"

$r = Invoke-Api "$base/roles/$newRoleId" "PUT" (@{ role_name = "越权修改"; description = "" } | ConvertTo-Json) $he
Record "R10 employee update role forbidden(403)" ($r.Status -eq 403) "HTTP $($r.Status)"

# ---- R11 删除：内置角色拒绝 / 自定义角色成功 ----
$r = Invoke-Api "$base/roles/1" "DELETE" $null $hb
Record "R11 delete builtin role rejected(400)" ($r.Status -eq 400) "HTTP $($r.Status)"

$r = Invoke-Api "$base/roles/$newRoleId" "DELETE" $null $hb
Record "R12 delete custom role ok(200)" ($r.Status -eq 200) "HTTP $($r.Status)"

$r = Invoke-Api "$base/roles/$newRoleId" "DELETE" $null $he
Record "R13 employee delete role forbidden(403)" ($r.Status -eq 403) "HTTP $($r.Status)"

# ---- R14 权限配置：无效权限校验 + 查询 ----
$r = Invoke-Api "$base/roles/permissions" "GET" $null $hb
$allPerms = @($r.Data)
Record "R14 permission list ok(200)" ($r.Status -eq 200 -and $allPerms.Count -ge 10) "HTTP $($r.Status) count=$($allPerms.Count)"
$userListPermId = ($allPerms | Where-Object { $_.permission_code -eq "user:list" } | Select-Object -First 1).id

$r = Invoke-Api "$base/roles/permissions" "POST" (@{ role_id = 3; permission_ids = @(99999) } | ConvertTo-Json) $hb
Record "R15 invalid permission_id rejected(4xx)" ($r.Status -eq 400 -or $r.Status -eq 422) "HTTP $($r.Status)"

# ---- R16 权限变更实时生效（无需重新登录）----
# 1) employee 初始无 user:list → GET /users 403
$r = Invoke-Api "$base/users?page=1&page_size=1" "GET" $null $he
Record "R16a employee GET /users forbidden(403)" ($r.Status -eq 403) "HTTP $($r.Status)"

# 2) boss 给 employee 角色追加 user:list 权限
$r = Invoke-Api "$base/roles/3/permissions" "GET" $null $hb
$curIds = @($r.Data | ForEach-Object { $_.id })
if ($curIds -notcontains $userListPermId) { $curIds += $userListPermId }
$r = Invoke-Api "$base/roles/permissions" "POST" (@{ role_id = 3; permission_ids = $curIds } | ConvertTo-Json) $hb
Record "R16b assign user:list to employee ok(200)" ($r.Status -eq 200) "HTTP $($r.Status)"

# 3) employee 使用【同一 token】立即访问 → 应放行（缓存已失效，实时生效）
$r = Invoke-Api "$base/users?page=1&page_size=1" "GET" $null $he
Record "R16c same token now allowed(200) 实时生效" ($r.Status -eq 200) "HTTP $($r.Status)"

# 4) boss 撤销 → 同一 token 立即恢复 403
$r = Invoke-Api "$base/roles/permissions" "POST" (@{ role_id = 3; permission_ids = ($curIds | Where-Object { $_ -ne $userListPermId }) } | ConvertTo-Json) $hb
Record "R16d revoke user:list ok(200)" ($r.Status -eq 200) "HTTP $($r.Status)"

$r = Invoke-Api "$base/users?page=1&page_size=1" "GET" $null $he
Record "R16e same token forbidden again(403) 实时撤销" ($r.Status -eq 403) "HTTP $($r.Status)"

# ---- R17 审计：角色创建/删除/权限变更落库 ----
$r = Invoke-Api "$base/audit/logs?module=role&page_size=50" "GET" $null $hb
$roleAudit = @($r.Data.items | Where-Object { $_.target_id -eq $newRoleId -or $_.detail -match $code })
Record "R17 audit logs contain role ops" ($roleAudit.Count -ge 3) "matched=$($roleAudit.Count)"

# ============================ Summary ============================
Write-Output "`n==================== Summary ===================="
Write-Output "PASS: $($script:pass)   FAIL: $($script:fail)"
if ($script:fail -eq 0) { Write-Output "RESULT: ALL PASSED (100%)" } else { Write-Output "RESULT: HAS FAILURES" }
