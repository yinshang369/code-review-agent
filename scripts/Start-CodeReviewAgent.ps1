[CmdletBinding()]
param(
    [ValidateRange(1, 65535)][int]$BackendPort = 8000,
    [ValidateRange(1, 65535)][int]$FrontendPort = 5173
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot

function Import-ExampleEnv([string]$Path) {
    if (-not (Test-Path -LiteralPath $Path -PathType Leaf)) { return }
    foreach ($line in Get-Content -LiteralPath $Path) {
        $trimmed = $line.Trim()
        if (-not $trimmed -or $trimmed.StartsWith('#')) { continue }
        if ($trimmed -notmatch '^([A-Za-z_][A-Za-z0-9_]*)=(.*)$') {
            throw "Invalid .env entry: $line"
        }
        $name, $value = $Matches[1], $Matches[2]
        [Environment]::SetEnvironmentVariable($name, $value, 'Process')
    }
}

function Assert-Command([string]$Name) {
    if (-not (Get-Command $Name -ErrorAction SilentlyContinue)) {
        throw "Required command '$Name' was not found on PATH."
    }
}

Import-ExampleEnv (Join-Path $root '.env')
$runtimeSetting = if ($env:CODE_REVIEW_RUNTIME_ROOT) { $env:CODE_REVIEW_RUNTIME_ROOT } else { 'runtime' }
if ([IO.Path]::IsPathRooted($runtimeSetting)) {
    $runtime = [IO.Path]::GetFullPath($runtimeSetting)
} else {
    $runtime = [IO.Path]::GetFullPath((Join-Path $root $runtimeSetting))
}
$pidFile = Join-Path $runtime 'processes.json'
Assert-Command python
Assert-Command node
Assert-Command npm
& python -c "import fastapi, httpx, langgraph, pydantic, uvicorn"
if ($LASTEXITCODE -ne 0) { throw 'Python dependencies are missing. Run: python -m pip install -e .[dev]' }
if (-not (Test-Path -LiteralPath (Join-Path $root 'frontend/node_modules') -PathType Container)) {
    throw 'Frontend dependencies are missing. Run: npm --prefix frontend ci'
}

New-Item -ItemType Directory -Force -Path $runtime | Out-Null
if (Test-Path -LiteralPath $pidFile -PathType Leaf) {
    & (Join-Path $PSScriptRoot 'Stop-CodeReviewAgent.ps1')
}

$pythonArgs = @('-m', 'uvicorn', 'code_review_agent.api:app', '--app-dir', $root, '--host', '127.0.0.1', '--port', "$BackendPort")
$backend = Start-Process -FilePath 'python' -ArgumentList $pythonArgs -WorkingDirectory $root -WindowStyle Hidden -PassThru
$viteScript = Join-Path $root 'frontend/node_modules/vite/bin/vite.js'
$frontendArgs = @($viteScript, '--host', '127.0.0.1', '--port', "$FrontendPort")
$frontend = Start-Process -FilePath 'node' -ArgumentList $frontendArgs -WorkingDirectory (Join-Path $root 'frontend') -WindowStyle Hidden -PassThru

@{
    backend = @{ pid = $backend.Id; marker = 'code_review_agent.api:app'; port = $BackendPort }
    frontend = @{ pid = $frontend.Id; marker = 'vite/bin/vite.js'; port = $FrontendPort }
} | ConvertTo-Json | Set-Content -LiteralPath $pidFile -Encoding utf8

Write-Host "Started backend http://127.0.0.1:$BackendPort and frontend http://127.0.0.1:$FrontendPort"
