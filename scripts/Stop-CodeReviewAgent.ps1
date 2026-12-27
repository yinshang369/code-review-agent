[CmdletBinding()]
param()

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
        [Environment]::SetEnvironmentVariable($Matches[1], $Matches[2], 'Process')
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
if (-not (Test-Path -LiteralPath $pidFile -PathType Leaf)) {
    Write-Host 'No Code Review Agent PID file found.'
    exit 0
}

$processes = Get-Content -Raw -LiteralPath $pidFile | ConvertFrom-Json
$canRemovePidFile = $true

function Stop-ProcessTree([System.Diagnostics.Process]$Process) {
    if ($env:OS -eq 'Windows_NT') {
        & taskkill.exe /PID $Process.Id /T /F 2>$null | Out-Null
        if ($LASTEXITCODE -ne 0 -and $null -ne (Get-Process -Id $Process.Id -ErrorAction SilentlyContinue)) {
            Stop-Process -Id $Process.Id -ErrorAction Stop
        }
    } else {
        Stop-Process -Id $Process.Id -ErrorAction Stop
    }
}

foreach ($component in @('backend', 'frontend')) {
    $record = $processes.$component
    if ($null -eq $record) { Write-Warning "PID file is missing the $component record."; $canRemovePidFile = $false; continue }
    if ($record.role -ne $component -or [string]$record.port -notmatch '^\d+$' -or [int]$record.port -lt 1 -or [int]$record.port -gt 65535 -or [string]::IsNullOrWhiteSpace($record.executable_path) -or [string]::IsNullOrWhiteSpace($record.start_time_utc)) {
        Write-Warning "Refusing to stop ${component}: PID record is incomplete or has an invalid fixed role/port."
        $canRemovePidFile = $false
        continue
    }
    $process = Get-Process -Id $record.pid -ErrorAction SilentlyContinue
    if ($null -eq $process) { continue }
    try {
        $actualPath = [IO.Path]::GetFullPath($process.Path)
        $expectedPath = [IO.Path]::GetFullPath([string]$record.executable_path)
        $actualStart = $process.StartTime.ToUniversalTime()
        $expectedStartRaw = $record.start_time_utc
        if ($expectedStartRaw -is [datetime]) {
            # Windows PowerShell/ConvertFrom-Json can auto-convert ISO strings to
            # DateTime. Preserve that value instead of round-tripping it through
            # a culture-dependent string and accidentally shifting the timezone.
            $expectedStart = if ($expectedStartRaw.Kind -eq [DateTimeKind]::Unspecified) {
                [datetime]::SpecifyKind($expectedStartRaw, [DateTimeKind]::Utc)
            } else {
                $expectedStartRaw.ToUniversalTime()
            }
        } else {
            $expectedStart = ([datetimeoffset]::Parse(
                [string]$expectedStartRaw,
                [Globalization.CultureInfo]::InvariantCulture,
                [Globalization.DateTimeStyles]::RoundtripKind
            )).UtcDateTime
        }
    } catch {
        Write-Warning "Refusing to stop PID $($record.pid): process identity could not be read."
        $canRemovePidFile = $false
        continue
    }
    if ($actualPath -ine $expectedPath -or $actualStart -ne $expectedStart) {
        Write-Warning "Refusing to stop PID $($record.pid): executable path or UTC start time does not exactly match the PID record."
        $canRemovePidFile = $false
        continue
    }
    Stop-ProcessTree $process
    $deadline = [datetime]::UtcNow.AddSeconds(5)
    while ($null -ne (Get-Process -Id $process.Id -ErrorAction SilentlyContinue) -and [datetime]::UtcNow -lt $deadline) { Start-Sleep -Milliseconds 100 }
    if ($null -ne (Get-Process -Id $process.Id -ErrorAction SilentlyContinue)) { throw "PID $($process.Id) did not exit after the stop request." }
    Write-Host "Stopped $component PID $($process.Id)."
}
if ($canRemovePidFile) {
    Remove-Item -LiteralPath $pidFile -Force
} else {
    throw 'One or more PID records could not be safely matched; PID file was retained.'
}
