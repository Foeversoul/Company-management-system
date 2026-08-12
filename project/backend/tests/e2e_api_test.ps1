# =============================================================================
# Module API integration tests: C2 Announcement / C3 Salary / C4 AI Service
# Coverage: core function, permission matrix, boundary, exception, data flow
# Run: PowerShell <this file> (project containers must be running)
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

# Clear rate-limit counters for a user (test env only, avoid B1 interference)
function Reset-Limit([int]$userId) {
    Invoke-Expression "$redisCmd del rate_limit:$userId:write rate_limit:$userId:read rate_limit:$userId:chat" | Out-Null
}

function Login($username) {
    $body = @{ username = $username; password = "123456" } | ConvertTo-Json
    $r = Invoke-RestMethod -Uri "$base/auth/login" -Method Post -Body $body -ContentType "application/json; charset=utf-8"
    return $r.data.access_token
}

# Unified API caller: 4xx/5xx returns {Status, Data, Message} instead of throwing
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

# ============================ C2 Announcement ============================
Write-Output "`n==================== C2 Announcement ===================="
Reset-Limit 1; Reset-Limit 2; Reset-Limit 3

# ANN-01 permission: employee create -> 403
$r = Invoke-Api "$base/announcements" "POST" (@{ title = "E2E-NoAuth-$stamp"; content = "x"; department_scope = "all"; status = 1 } | ConvertTo-Json) $he
Record "ANN-01 employee create forbidden(403)" ($r.Status -eq 403) "HTTP $($r.Status)"

# ANN-02 permission: finance create -> 200
$r = Invoke-Api "$base/announcements" "POST" (@{ title = "E2E-Fin-$stamp"; content = "e2e-finance-content"; department_scope = "finance_dept"; status = 1 } | ConvertTo-Json) $hf
Record "ANN-02 finance create ok(200)" ($r.Status -eq 200 -and $null -ne $r.Data.id) "HTTP $($r.Status) id=$($r.Data.id)"
$finAnnId = $r.Data.id

# ANN-03 permission: employee update status -> 403
$r = Invoke-Api "$base/announcements/$finAnnId/status?status=2" "PUT" $null $he
Record "ANN-03 employee status change forbidden(403)" ($r.Status -eq 403) "HTTP $($r.Status)"

# ANN-04 permission: boss update status -> 200
$r = Invoke-Api "$base/announcements/$finAnnId/status?status=2" "PUT" $null $hb
Record "ANN-04 boss take-down ok(200)" ($r.Status -eq 200 -and $r.Data.status -eq 2) "HTTP $($r.Status)"

# ANN-05 boundary: title over 255 chars -> 422
$longTitle = "E2E-" + ("a" * 260)
$r = Invoke-Api "$base/announcements" "POST" (@{ title = $longTitle; content = "x"; department_scope = "all" } | ConvertTo-Json) $hb
Record "ANN-05 long title rejected(422)" ($r.Status -eq 422) "HTTP $($r.Status)"

# ANN-06 boundary: status out of range(5) -> 422
$r = Invoke-Api "$base/announcements" "POST" (@{ title = "E2E-Status-$stamp"; content = "x"; department_scope = "all"; status = 5 } | ConvertTo-Json) $hb
Record "ANN-06 status 5 rejected(422)" ($r.Status -eq 422) "HTTP $($r.Status)"

# ANN-07 visibility: employee list must NOT contain finance-only announcement
$r = Invoke-Api "$base/announcements" "GET" $null $he
$empVisibleIds = @($r.Data | ForEach-Object { $_.id })
Record "ANN-07 employee cannot see finance-only" ($empVisibleIds -notcontains $finAnnId) "id=$finAnnId"

# ANN-08 visibility: finance list must contain it
$r = Invoke-Api "$base/announcements" "GET" $null $hf
$finVisibleIds = @($r.Data | ForEach-Object { $_.id })
Record "ANN-08 finance sees finance-only" ($finVisibleIds -contains $finAnnId)

# ANN-09 detail: existing returns content
$r = Invoke-Api "$base/announcements/$finAnnId" "GET" $null $he
Record "ANN-09 detail query ok" ($r.Status -eq 200 -and $r.Data.content -eq "e2e-finance-content")
# ANN-10 detail: missing returns empty data
$r = Invoke-Api "$base/announcements/9999999" "GET" $null $he
Record "ANN-10 detail missing returns null" ($r.Status -eq 200 -and $null -eq $r.Data)

# ANN-11 data flow: after take-down employee list hides it
$r = Invoke-Api "$base/announcements" "GET" $null $he
$empIdsAfter = @($r.Data | ForEach-Object { $_.id })
Record "ANN-11 taken-down hidden from employee" ($empIdsAfter -notcontains $finAnnId)

# ANN-12 admin visibility: boss sees taken-down one
$r = Invoke-Api "$base/announcements" "GET" $null $hb
$bossIds = @($r.Data | ForEach-Object { $_.id })
Record "ANN-12 boss sees all including taken-down" ($bossIds -contains $finAnnId)

# ============================ C3 Salary ============================
Write-Output "`n==================== C3 Salary ===================="
Reset-Limit 1; Reset-Limit 2; Reset-Limit 3

# Unique salary month (each run uses a different year to avoid uk_user_month conflict)
$salYear = 2099 + ($stamp % 40)
$salMonth = "$salYear-01"

# SAL-01 permission: employee create -> 403
$r = Invoke-Api "$base/salaries" "POST" (@{ user_id = 3; salary_month = $salMonth; base_pay = 7000 } | ConvertTo-Json) $he
Record "SAL-01 employee create forbidden(403)" ($r.Status -eq 403) "HTTP $($r.Status)"

# SAL-02 permission: finance create -> 200
$r = Invoke-Api "$base/salaries" "POST" (@{ user_id = 3; salary_month = $salMonth; base_pay = 7000; bonus = 500; deduction = 0 } | ConvertTo-Json) $hf
Record "SAL-02 finance create ok(200)" ($r.Status -eq 200 -and $null -ne $r.Data.id) "HTTP $($r.Status) id=$($r.Data.id)"
$salId = $r.Data.id

# SAL-17 exception: duplicate user+month -> 400 (was 500 before fix)
$r = Invoke-Api "$base/salaries" "POST" (@{ user_id = 3; salary_month = $salMonth; base_pay = 7000 } | ConvertTo-Json) $hf
Record "SAL-17 duplicate month rejected(400)" ($r.Status -eq 400) "HTTP $($r.Status)"

# SAL-03 boundary: bad month format -> 422
$r = Invoke-Api "$base/salaries" "POST" (@{ user_id = 3; salary_month = "2099-8"; base_pay = 7000 } | ConvertTo-Json) $hb
Record "SAL-03 bad month format rejected(422)" ($r.Status -eq 422) "HTTP $($r.Status)"

# SAL-04 boundary: negative amount -> 422
$r = Invoke-Api "$base/salaries" "POST" (@{ user_id = 3; salary_month = "2099-02"; base_pay = -100 } | ConvertTo-Json) $hb
Record "SAL-04 negative amount rejected(422)" ($r.Status -eq 422) "HTTP $($r.Status)"

# SAL-05 data scope: employee sees own record
$r = Invoke-Api "$base/salaries?page=1&page_size=100" "GET" $null $he
$empSalaryIds = @($r.Data.items | ForEach-Object { $_.id })
Record "SAL-05 employee sees own salary" ($empSalaryIds -contains $salId -and $r.Data.items.Count -ge 1)

# SAL-06 data scope: finance sees all company records
$r = Invoke-Api "$base/salaries?page=1&page_size=100" "GET" $null $hf
$finSalaryIds = @($r.Data.items | ForEach-Object { $_.id })
Record "SAL-06 finance sees all company" ($finSalaryIds -contains $salId)

# SAL-07 boundary: single mode incomplete -> 422
$r = Invoke-Api "$base/salaries?field=total&operator=gt" "GET" $null $he
Record "SAL-07 incomplete single mode rejected(422)" ($r.Status -eq 422) "HTTP $($r.Status)"

# SAL-08 boundary: min > max -> 422
$r = Invoke-Api "$base/salaries?min_value=9000&max_value=1000" "GET" $null $he
Record "SAL-08 min>max rejected(422)" ($r.Status -eq 422) "HTTP $($r.Status)"

# SAL-09 single query: total > 7000 hits (total=7500)
$r = Invoke-Api "$base/salaries?field=total&operator=gt&value=7000&page=1&page_size=100" "GET" $null $hb
$gt7000 = @($r.Data.items | ForEach-Object { $_.id })
Record "SAL-09 single query total>7000 hits" ($gt7000 -contains $salId) "total=$($r.Data.total)"

# SAL-10 range query: 5000~8000 hits
$r = Invoke-Api "$base/salaries?min_value=5000&max_value=8000&page=1&page_size=100" "GET" $null $hb
$range5000 = @($r.Data.items | ForEach-Object { $_.id })
Record "SAL-10 range query 5000~8000 hits" ($range5000 -contains $salId)

# SAL-11 sorting: total desc non-increasing
$r = Invoke-Api "$base/salaries?order_field=total&order_dir=desc&page=1&page_size=100" "GET" $null $hb
$totalsDesc = @($r.Data.items | ForEach-Object { [double]$_.total })
$sortedOk = $true
for ($i = 1; $i -lt $totalsDesc.Count; $i++) { if ($totalsDesc[$i] -gt $totalsDesc[$i-1]) { $sortedOk = $false } }
Record "SAL-11 total desc sorted" $sortedOk

# SAL-12 permission: employee update -> 403
$r = Invoke-Api "$base/salaries/$salId" "PUT" (@{ bonus = 800 } | ConvertTo-Json) $he
Record "SAL-12 employee update forbidden(403)" ($r.Status -eq 403) "HTTP $($r.Status)"

# SAL-13 permission: finance update -> 200
$r = Invoke-Api "$base/salaries/$salId" "PUT" (@{ bonus = 800 } | ConvertTo-Json) $hf
Record "SAL-13 finance update ok(200)" ($r.Status -eq 200) "HTTP $($r.Status)"

# SAL-14 data flow: after update employee sees new total(7800)
$r = Invoke-Api "$base/salaries?page=1&page_size=100" "GET" $null $he
$item = $r.Data.items | Where-Object { $_.id -eq $salId } | Select-Object -First 1
Record "SAL-14 updated total visible to employee" ($null -ne $item -and $item.total -eq "7800.00") "total=$($item.total)"

# SAL-15 exception: update missing salary -> 404
$r = Invoke-Api "$base/salaries/9999999" "PUT" (@{ bonus = 1 } | ConvertTo-Json) $hb
Record "SAL-15 update missing returns(404)" ($r.Status -eq 404) "HTTP $($r.Status)"

# SAL-16 audit flow: operation_logs contains salaries record
$r = Invoke-Api "$base/audit/logs?limit=100" "GET" $null $hb
$auditTargets = @($r.Data | ForEach-Object { "$($_.target_table):$($_.target_id)" })
Record "SAL-16 audit logs contain salary ops" ($auditTargets -contains "salaries:$salId")

# ============================ C4 AI Service ============================
Write-Output "`n==================== C4 AI Service ===================="
Reset-Limit 1; Reset-Limit 3

# AI-01 status: active provider + 3 providers
$r = Invoke-Api "$base/ai-service/status" "GET" $null $he
$providers = @($r.Data.providers | ForEach-Object { $_.provider })
Record "AI-01 status lists 3 providers" ($r.Status -eq 200 -and $providers.Count -eq 3 -and ($providers -contains "auto") -and ($providers -contains "cloud") -and ($providers -contains "dify"))

# AI-02 any logged-in user can switch (employee -> cloud)
$r = Invoke-Api "$base/ai-service/switch" "POST" (@{ provider = "cloud" } | ConvertTo-Json) $he
Record "AI-02 employee switch to cloud ok" ($r.Status -eq 200 -and $r.Data.switched -eq $true) "msg=$($r.Data.message)"

# AI-03 data flow: status reflects cloud after switch
$r = Invoke-Api "$base/ai-service/status" "GET" $null $he
Record "AI-03 status consistent after switch" ($r.Data.active_provider -eq "cloud")

# AI-04 same target: no re-switch
$r = Invoke-Api "$base/ai-service/switch" "POST" (@{ provider = "cloud" } | ConvertTo-Json) $he
Record "AI-04 same target not switched" ($r.Status -eq 200 -and $r.Data.switched -eq $false)

# AI-05 exception: invalid provider -> 422
$r = Invoke-Api "$base/ai-service/switch" "POST" (@{ provider = "local" } | ConvertTo-Json) $he
Record "AI-05 invalid provider rejected(422)" ($r.Status -eq 422) "HTTP $($r.Status)"

# AI-06 history: new record + operator_id filter
$r = Invoke-Api "$base/ai-service/switches?operator_id=3&page=1&page_size=20" "GET" $null $he
Record "AI-06 switch history filter by operator" ($r.Data.total -ge 1 -and $r.Data.items[0].to_provider -eq "cloud")

# AI-07 restore: switch back to auto and verify
$r = Invoke-Api "$base/ai-service/switch" "POST" (@{ provider = "auto" } | ConvertTo-Json) $he
$r2 = Invoke-Api "$base/ai-service/status" "GET" $null $he
Record "AI-07 restore auto consistent" ($r2.Data.active_provider -eq "auto")

# ============================ Summary ============================
Write-Output "`n==================== Summary ===================="
Write-Output "PASS: $($script:pass)   FAIL: $($script:fail)"
if ($script:fail -eq 0) { Write-Output "RESULT: ALL PASSED (100%)" } else { Write-Output "RESULT: HAS FAILURES" }
