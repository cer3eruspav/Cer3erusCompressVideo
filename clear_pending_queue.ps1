$ErrorActionPreference = "Stop"

$StatePath = Join-Path $PSScriptRoot "conversion-state.json"
$WorkerEntryPoints = @(
    (Join-Path $PSScriptRoot "Main.py"),
    (Join-Path $PSScriptRoot "ThaiVersion\Main.py")
)
$WorkerPattern = ($WorkerEntryPoints | ForEach-Object { [regex]::Escape($_) }) -join "|"
$CurrentProcessId = $PID

try {
    $WorkerProcesses = @(
        Get-CimInstance -ClassName Win32_Process |
            Where-Object {
                $_.ProcessId -ne $CurrentProcessId -and
                $_.Name -in @("python.exe", "pythonw.exe", "py.exe") -and
                $_.CommandLine -match $WorkerPattern
            }
    )
} catch {
    Write-Error "Unable to check whether Cer3erusCompressVideo is running: $($_.Exception.Message)"
    exit 1
}

if ($WorkerProcesses.Count -gt 0) {
    Write-Error "Cer3erusCompressVideo is running. Stop it before clearing the pending queue."
    exit 1
}

if (-not (Test-Path -LiteralPath $StatePath -PathType Leaf)) {
    Write-Host "No pending queue checkpoint was found."
    exit 0
}

try {
    $PendingJobs = @(Get-Content -LiteralPath $StatePath -Raw | ConvertFrom-Json)
} catch {
    Write-Error "The queue checkpoint could not be read; it was not removed: $($_.Exception.Message)"
    exit 1
}

try {
    Remove-Item -LiteralPath $StatePath -Force -ErrorAction Stop
} catch {
    Write-Error "The queue checkpoint could not be removed: $($_.Exception.Message)"
    exit 1
}

Write-Host "Cleared the pending queue checkpoint."
Write-Host "Source and output media files were not deleted."
