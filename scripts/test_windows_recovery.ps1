[CmdletBinding()]
param(
    [string]$DestinationRoot = (Join-Path $env:TEMP ("hf-recovery-windows-drill-" + [guid]::NewGuid().ToString("N"))),
    [switch]$RequireSeparateVolume
)

$ErrorActionPreference = "Stop"
$repoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$destinationRoot = [System.IO.Path]::GetFullPath($DestinationRoot)
$sourceRoot = Join-Path $env:TEMP ("hf-recovery-source-" + [guid]::NewGuid().ToString("N"))
$sourceVolume = [System.IO.Path]::GetPathRoot($sourceRoot)
$destinationVolume = [System.IO.Path]::GetPathRoot($destinationRoot)
$separateVolume = -not ($sourceVolume.Equals($destinationVolume, [System.StringComparison]::OrdinalIgnoreCase))

if ($RequireSeparateVolume -and -not $separateVolume) {
    throw "Destination must be on a different volume. Source volume: $sourceVolume; destination volume: $destinationVolume"
}
if (Test-Path -LiteralPath $destinationRoot) {
    if (@(Get-ChildItem -LiteralPath $destinationRoot -Force).Count -gt 0) {
        throw "Refusing to use non-empty destination root: $destinationRoot"
    }
} else {
    New-Item -ItemType Directory -Path $destinationRoot | Out-Null
}

$logPath = Join-Path $destinationRoot "windows-recovery-drill.log"
$resultPath = Join-Path $destinationRoot "windows-recovery-drill-result.json"
$policyPath = Join-Path $destinationRoot "policy.json"
$snapshotTamper = Join-Path $destinationRoot "snapshot-tamper"
$snapshotClean = Join-Path $destinationRoot "snapshot-clean"
$staging = Join-Path $destinationRoot "restore-staging"

function Invoke-Python {
    param(
        [Parameter(Mandatory = $true)][string[]]$Arguments,
        [int]$ExpectedExitCode = 0
    )
    $display = "python " + ($Arguments -join " ")
    Add-Content -LiteralPath $logPath -Value ([Environment]::NewLine + "> " + $display)
    & python @Arguments 2>&1 | Tee-Object -FilePath $logPath -Append
    $actualExitCode = $LASTEXITCODE
    if ($actualExitCode -ne $ExpectedExitCode) {
        throw "Expected exit code $ExpectedExitCode but received $actualExitCode for: $display"
    }
}

try {
    New-Item -ItemType Directory -Path (Join-Path $sourceRoot "project\docs") -Force | Out-Null
    Set-Content -LiteralPath (Join-Path $sourceRoot "project\docs\guide.txt") -Value "Synthetic Windows recovery fixture." -Encoding utf8NoBOM
    Set-Content -LiteralPath (Join-Path $sourceRoot ".env") -Value "FAKE_SECRET=not-real" -Encoding utf8NoBOM

    $policy = @{
        schema_version = 1
        source_roots = @($sourceRoot)
        destination_root = $snapshotClean
        exclude_directory_names = @(".git", "node_modules", "__pycache__")
        exclude_file_names = @(".env")
        exclude_extensions = @(".key", ".pem")
        max_file_size_mb = 2
        copy_symlinks = $false
    }
    $policy | ConvertTo-Json -Depth 8 | Set-Content -LiteralPath $policyPath -Encoding utf8NoBOM

    Push-Location $repoRoot
    try {
        Invoke-Python @("scripts/recovery.py", "plan", "--config", $policyPath)
        Invoke-Python @("scripts/recovery.py", "snapshot", "--config", $policyPath, "--output", $snapshotTamper, "--execute")
        Invoke-Python @("scripts/recovery.py", "verify", $snapshotTamper)

        $tamperTarget = Join-Path $snapshotTamper "root-0\project\docs\guide.txt"
        Set-Content -LiteralPath $tamperTarget -Value "tampered" -Encoding utf8NoBOM
        Invoke-Python @("scripts/recovery.py", "verify", $snapshotTamper) -ExpectedExitCode 2

        Invoke-Python @("scripts/recovery.py", "snapshot", "--config", $policyPath, "--output", $snapshotClean, "--execute")
        Invoke-Python @("scripts/restore_local_snapshot.py", $snapshotClean, "--output", $staging)
    } finally {
        Pop-Location
    }

    $original = Join-Path $sourceRoot "project\docs\guide.txt"
    $restored = Join-Path $staging "root-0\project\docs\guide.txt"
    $originalHash = (Get-FileHash -LiteralPath $original -Algorithm SHA256).Hash
    $restoredHash = (Get-FileHash -LiteralPath $restored -Algorithm SHA256).Hash
    if ($originalHash -ne $restoredHash) {
        throw "Restored SHA-256 does not match original fixture."
    }
    if (Test-Path -LiteralPath (Join-Path $staging "root-0\.env")) {
        throw "Excluded .env fixture unexpectedly appeared in restore staging."
    }

    $result = [ordered]@{
        result = "PASS"
        operating_system = [System.Environment]::OSVersion.VersionString
        powershell_version = $PSVersionTable.PSVersion.ToString()
        source_volume = $sourceVolume
        destination_volume = $destinationVolume
        separate_volume = $separateVolume
        source_fixture = $original
        snapshot_tamper_fixture = $snapshotTamper
        clean_snapshot = $snapshotClean
        restore_staging = $staging
        original_sha256 = $originalHash
        restored_sha256 = $restoredHash
        logs = $logPath
    }
    $result | ConvertTo-Json -Depth 6 | Set-Content -LiteralPath $resultPath -Encoding utf8NoBOM
    $result | ConvertTo-Json -Depth 6
    Write-Host "RESULT=PASS windows_synthetic_recovery=true separate_volume=$separateVolume"
    Write-Host "Evidence: $resultPath"
} catch {
    $failure = [ordered]@{
        result = "FAIL"
        error = $_.Exception.Message
        source_volume = $sourceVolume
        destination_volume = $destinationVolume
        separate_volume = $separateVolume
        logs = $logPath
    }
    $failure | ConvertTo-Json -Depth 6 | Set-Content -LiteralPath $resultPath -Encoding utf8NoBOM
    Write-Error $_
    throw
}
