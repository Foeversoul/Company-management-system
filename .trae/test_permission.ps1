# AI chat permission control E2E test script
$ErrorActionPreference = "Continue"
$BaseUrl = "http://localhost:8000/api/v1"
$OutputEncoding = [System.Text.Encoding]::UTF8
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
        if ($body.Length -gt 250) { $body = $body.Substring(0,250) + "..." }
        $result = if ($status -eq $expectedStatus) { "PASS" } else { "FAIL(exp $expectedStatus got $status)" }
        $color = if($status -eq $expectedStatus){'Green'}else{'Red'}
        Write-Host "[$result] $name -> $method $path  HTTP $status" -ForegroundColor $color
        Write-Host "    body: $body" -ForegroundColor DarkGray
        return $resp.Content
    } catch {
        $status = $_.Exception.Response.StatusCode.value__
        $body = ""
        try {
            $stream = $_.Exception.Response.GetResponseStream()
            $reader = New-Object System.IO.StreamReader($stream)
            $body = $reader.ReadToEnd()
            if ($body.Length -gt 250) { $body = $body.Substring(0,250) + "..." }
        } catch {}
        $result = if ($status -eq $expectedStatus) { "PASS" } else { "FAIL(exp $expectedStatus got $status)" }
        $color = if($status -eq $expectedStatus){'Green'}else{'Red'}
        Write-Host "[$result] $name -> $method $path  HTTP $status" -ForegroundColor $color
        Write-Host "    body: $body" -ForegroundColor DarkGray
        return $body
    }
}

Write-Host "===== 1. Login three roles =====" -ForegroundColor Cyan
$boss = Login "boss" "123456"
$finance = Login "finance" "123456"
$employee = Login "employee" "123456"
Write-Host "boss(uid=$($boss.user_id)) finance(uid=$($finance.user_id)) employee(uid=$($employee.user_id))"
Write-Host ""

Write-Host "===== 2. Self sessions GET /chat/sessions (all roles expect 200) =====" -ForegroundColor Cyan
TestApi "boss-self-sessions" $boss.access_token "GET" "/chat/sessions" 200 | Out-Null
TestApi "finance-self-sessions" $finance.access_token "GET" "/chat/sessions" 200 | Out-Null
TestApi "employee-self-sessions" $employee.access_token "GET" "/chat/sessions" 200 | Out-Null
Write-Host ""

Write-Host "===== 3. All sessions GET /chat/sessions/all =====" -ForegroundColor Cyan
Write-Host "  expect: boss=200(all) finance=200(dept) employee=403(denied)" -ForegroundColor DarkYellow
TestApi "boss-all-sessions" $boss.access_token "GET" "/chat/sessions/all" 200 | Out-Null
TestApi "finance-dept-sessions" $finance.access_token "GET" "/chat/sessions/all" 200 | Out-Null
TestApi "employee-all-sessions-deny" $employee.access_token "GET" "/chat/sessions/all" 403 | Out-Null
Write-Host ""

Write-Host "===== 4. Delete other user sessions (batch manage) =====" -ForegroundColor Cyan
Write-Host "  DELETE /chat/users/{user_id}/sessions  expect: boss=200 finance=403 employee=403" -ForegroundColor DarkYellow
TestApi "boss-del-emp-sessions" $boss.access_token "DELETE" "/chat/users/3/sessions" 200 | Out-Null
TestApi "finance-del-emp-sessions-deny" $finance.access_token "DELETE" "/chat/users/3/sessions" 403 | Out-Null
TestApi "employee-del-emp-sessions-deny" $employee.access_token "DELETE" "/chat/users/3/sessions" 403 | Out-Null
Write-Host ""

Write-Host "===== 5. Permission check logs GET /audit/permission-checks =====" -ForegroundColor Cyan
TestApi "boss-view-perm-logs" $boss.access_token "GET" "/audit/permission-checks?limit=20" 200 | Out-Null
TestApi "boss-view-denied-logs" $boss.access_token "GET" "/audit/permission-checks?result=denied&limit=20" 200 | Out-Null
Write-Host ""

Write-Host "===== DONE =====" -ForegroundColor Cyan
