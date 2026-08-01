[CmdletBinding()]
param(
    [ValidateRange(1, 65535)][int]$BackendPort = 8000,
    [ValidateRange(1, 65535)][int]$FrontendPort = 5173
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$frontendRoot = Join-Path $root 'frontend'

function Import-ExampleEnv([string]$Path) {
    if (-not (Test-Path -LiteralPath $Path -PathType Leaf)) { return }
    foreach ($line in Get-Content -LiteralPath $Path) {
        $trimmed = $line.Trim()
        if (-not $trimmed -or $trimmed.StartsWith('#')) { continue }
        if ($trimmed -notmatch '^([A-Za-z_][A-Za-z0-9_]*)=(.*)$') {
            throw "Invalid .env entry: $line"
        }
        [Environment]::SetEnvironmentVariable($Matches[1], $Matches[2], 'Process')
    }
}

function Get-Executable([string]$Name) {
    $command = Get-Command $Name -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1
    if ($null -eq $command) { throw "Required command '$Name' was not found on PATH." }
    return $command.Source
}

function Get-ProcessRecord([System.Diagnostics.Process]$Process, [string]$Role, [int]$Port) {
    $Process.Refresh()
    return @{
        pid = $Process.Id
        role = $Role
        port = $Port
        executable_path = [IO.Path]::GetFullPath($Process.Path)
        start_time_utc = $Process.StartTime.ToUniversalTime().ToString('o')
    }
}

function Stop-FreshProcess([System.Diagnostics.Process]$Process) {
    if ($null -eq $Process) { return }
    $current = Get-Process -Id $Process.Id -ErrorAction SilentlyContinue
    if ($null -ne $current) {
        Stop-Process -Id $Process.Id -ErrorAction SilentlyContinue
        $deadline = [datetime]::UtcNow.AddSeconds(5)
        while ($null -ne (Get-Process -Id $Process.Id -ErrorAction SilentlyContinue) -and [datetime]::UtcNow -lt $deadline) { Start-Sleep -Milliseconds 100 }
    }
}

Import-ExampleEnv (Join-Path $root '.env')
$runtimeSetting = if ($env:CODE_REVIEW_RUNTIME_ROOT) { $env:CODE_REVIEW_RUNTIME_ROOT } else { 'runtime' }
$runtime = if ([IO.Path]::IsPathRooted($runtimeSetting)) {
    [IO.Path]::GetFullPath($runtimeSetting)
} else {
    [IO.Path]::GetFullPath((Join-Path $root $runtimeSetting))
}
$pidFile = Join-Path $runtime 'processes.json'
$python = Get-Executable 'python'
$node = Get-Executable 'node'
$npm = Get-Executable 'npm'
$priorPythonPath = $env:PYTHONPATH
$env:PYTHONPATH = if ($priorPythonPath) { "src$([IO.Path]::PathSeparator)$priorPythonPath" } else { 'src' }

Push-Location $root
try {
    & $python -c "import code_review_agent, fastapi, httpx, langgraph, pydantic, uvicorn"
    if ($LASTEXITCODE -ne 0) { throw 'Python dependencies are missing. Run: python -m pip install -e .[dev]' }
} finally {
    Pop-Location
}
if (-not (Test-Path -LiteralPath (Join-Path $frontendRoot 'node_modules/vite/bin/vite.js') -PathType Leaf)) {
    throw 'Frontend dependencies are missing. Run: npm --prefix frontend ci'
}
Push-Location $frontendRoot
try {
    & $npm --version | Out-Null
    if ($LASTEXITCODE -ne 0) { throw 'npm is not available for the frontend.' }
} finally {
    Pop-Location
}

New-Item -ItemType Directory -Force -Path $runtime | Out-Null
if (Test-Path -LiteralPath $pidFile -PathType Leaf) {
    & (Join-Path $PSScriptRoot 'Stop-CodeReviewAgent.ps1')
    if (Test-Path -LiteralPath $pidFile -PathType Leaf) { throw 'Existing agent PID file could not be safely cleared.' }
}

$env:VITE_API_TARGET = "http://127.0.0.1:$BackendPort"
$backend = $null
$frontend = $null
try {
    $backend = Start-Process -FilePath $python -ArgumentList @('-m', 'uvicorn', 'code_review_agent.api:app', '--app-dir', 'src', '--host', '127.0.0.1', '--port', "$BackendPort") -WorkingDirectory $root -WindowStyle Hidden -PassThru
    $frontend = Start-Process -FilePath $node -ArgumentList @('.\node_modules\vite\bin\vite.js', '--host', '127.0.0.1', '--port', "$FrontendPort") -WorkingDirectory $frontendRoot -WindowStyle Hidden -PassThru

    $deadline = [datetime]::UtcNow.AddSeconds(20)
    $healthy = $false
    while ([datetime]::UtcNow -lt $deadline) {
        if ($null -eq (Get-Process -Id $backend.Id -ErrorAction SilentlyContinue)) { throw 'Backend exited before becoming healthy.' }
        if ($null -eq (Get-Process -Id $frontend.Id -ErrorAction SilentlyContinue)) { throw 'Frontend exited before becoming healthy.' }
        try {
            $response = Invoke-WebRequest -Uri "http://127.0.0.1:$BackendPort/health" -UseBasicParsing -TimeoutSec 1
            if ($response.StatusCode -eq 200) { $healthy = $true; break }
        } catch {
            # The server may still be starting; retry until the deadline.
        }
        Start-Sleep -Milliseconds 250
    }
    if (-not $healthy) { throw 'Backend health endpoint did not return HTTP 200 before the startup deadline.' }

    @{
        backend = Get-ProcessRecord $backend 'backend' $BackendPort
        frontend = Get-ProcessRecord $frontend 'frontend' $FrontendPort
    } | ConvertTo-Json | Set-Content -LiteralPath $pidFile -Encoding utf8
} catch {
    Stop-FreshProcess $frontend
    Stop-FreshProcess $backend
    throw
}

Write-Host "Started backend http://127.0.0.1:$BackendPort and frontend http://127.0.0.1:$FrontendPort"
