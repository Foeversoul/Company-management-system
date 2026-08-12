# Row-level permission test on a specific session
$ErrorActionPreference = "Continue"
$BaseUrl = "http://localhost:8000/api/v1"
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8

function Login($username, $password) {
    $body = "{`"username`":`"$username`",`"password`":`"$password`"}"
    $resp = Invoke-RestMethod -Uri "$BaseUrl/auth/login" -Method Post -Body $body -ContentType "application/json"
    return $resp.data
}

function TestApi($name, $token, $method, $path, $expectedStatus) {
    $headers = @{ Authorization = "Bearer $token" }
    try {
        if ($method -eq "GET") {
            $resp = Invoke-WebRequest -Uri "$BaseUrl$path" -Method Get -Headers $headers -UseBasicParsing
        } elseif ($method -eq "DELETE") {
            $resp = Invoke-WebRequest -Uri "$BaseUrl$path" -Method Delete -Headers $headers -UseBasicParsing
        }
        $status = $resp.StatusCode
        $body = $resp.Content
        if ($body.Length -gt 220) { $body = $body.Substring(0,220) + "..." }
        $result = if ($status -eq $expectedStatus) { "PASS" } else { "FAIL(exp $expectedStatus got $status)" }
        $color = if($status -eq $expectedStatus){'Green'}else{'Red'}
        Write-Host "[$result] $name -> $method $path  HTTP $status" -ForegroundColor $color
        Write-Host "    body: $body" -ForegroundColor DarkGray
        return $status
    } catch {
        $status = $_.Exception.Response.StatusCode.value__
        $body = ""
        try {
            $stream = $_.Exception.Response.GetResponseStream()
            $reader = New-Object System.IO.StreamReader($stream)
            $body = $reader.ReadToEnd()
            if ($body.Length -gt 220) { $body = $body.Substring(0,220) + "..." }
        } catch {}
        $result = if ($status -eq $expectedStatus) { "PASS" } else { "FAIL(exp $expectedStatus got $status)" }
        $color = if($status -eq $expectedStatus){'Green'}else{'Red'}
        Write-Host "[$result] $name -> $method $path  HTTP $status" -ForegroundColor $color
        Write-Host "    body: $body" -ForegroundColor DarkGray
        return $status
    }
}

$boss = Login "boss" "123456"
$finance = Login "finance" "123456"
$employee = Login "employee" "123456"
$SID = "perm-fix-003"

Write-Host "===== Session: $SID (owner=employee uid=3 dept=技术部) =====" -ForegroundColor Cyan
Write-Host "  finance dept=财务部 (different) -> expect 403 for cross-dept access" -ForegroundColor DarkYellow
Write-Host ""

Write-Host "--- A. View session messages GET /chat/sessions/{sid}/messages ---" -ForegroundColor Cyan
TestApi "employee-view-own" $employee.access_token "GET" "/chat/sessions/$SID/messages" 200 | Out-Null
TestApi "boss-view-others" $boss.access_token "GET" "/chat/sessions/$SID/messages" 200 | Out-Null
TestApi "finance-view-cross-dept-deny" $finance.access_token "GET" "/chat/sessions/$SID/messages" 403 | Out-Null
Write-Host ""

Write-Host "--- B. Export session GET /chat/export/{sid} ---" -ForegroundColor Cyan
TestApi "employee-export-own" $employee.access_token "GET" "/chat/export/$SID" 200 | Out-Null
TestApi "boss-export-others" $boss.access_token "GET" "/chat/export/$SID" 200 | Out-Null
TestApi "finance-export-cross-dept-deny" $finance.access_token "GET" "/chat/export/$SID" 403 | Out-Null
Write-Host ""

Write-Host "--- C. Delete session DELETE /chat/sessions/{sid} ---" -ForegroundColor Cyan
Write-Host "  (finance/employee delete others -> 403; keep boss delete for last)" -ForegroundColor DarkYellow
TestApi "finance-delete-cross-dept-deny" $finance.access_token "DELETE" "/chat/sessions/$SID" 403 | Out-Null
TestApi "employee-delete-own" $employee.access_token "DELETE" "/chat/sessions/$SID" 200 | Out-Null
Write-Host ""

Write-Host "--- D. View non-existent session (expect 404) ---" -ForegroundColor Cyan
TestApi "boss-view-nonexist" $boss.access_token "GET" "/chat/sessions/nonexistent-xxx/messages" 404 | Out-Null
Write-Host ""

Write-Host "===== DONE =====" -ForegroundColor Cyan
