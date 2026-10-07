$ErrorActionPreference = 'Stop'
$projectRoot = 'C:\Users\Opera\Projects\DJAI'
$pythonPath = 'C:\jcad-ci\toolcache\Python\3.11.9\x64\python.exe'
$validatorPath = Join-Path $projectRoot '.runtime\validate_post494_cleanup.py'
$packetPath = Join-Path $projectRoot '.runtime\read-only-cleanup-4945154.json'
$resultPath = Join-Path $projectRoot '.runtime\post494-cleanup-result.json'
if (Test-Path -LiteralPath $resultPath) { throw 'A cleanup result already exists; inspect it before recovery.' }
$packet = Get-Content -LiteralPath $packetPath -Raw | ConvertFrom-Json
$preflight = Get-Content -LiteralPath (Join-Path $projectRoot '.runtime\post494-cleanup-preflight.json') -Raw | ConvertFrom-Json
if ($preflight.status -ne 'complete_read_only' -or $preflight.candidate_files_checked -ne 297) { throw 'Successful fixed preflight is required.' }
$removed = [System.Collections.Generic.List[object]]::new()
$record = [ordered]@{schema='djai.local-metadata-cleanup.v1';status='running';publication=$packet.published_commit;allowlist_sha256='61673e24820d4a5e7d6576822354405b29fd8e12926c2c1bfa6875b480710f8e';directories_removed=0;logical_deleted_bytes=0;removed=@();error=$null;limitations='Logical bytes only; no measured disk-free delta or open-handle attestation.'}
function Save-CleanupRecord {
    $record.removed = @($removed.ToArray())
    $record | ConvertTo-Json -Depth 6 | Set-Content -LiteralPath $resultPath -Encoding utf8
}
Save-CleanupRecord
try {
    foreach ($entry in $packet.candidate_files) {
        $validated = & $pythonPath -B $validatorPath file --path $entry.path 2>&1
        if ($LASTEXITCODE -ne 0) { throw ('Fresh file validator failed: ' + ($validated -join ' ')) }
        $processMatches = @(Get-CimInstance Win32_Process | Where-Object { $_.ProcessId -ne $PID -and $_.CommandLine -and $_.CommandLine.IndexOf([string]$entry.path,[StringComparison]::OrdinalIgnoreCase) -ge 0 })
        if ($processMatches.Count -ne 0) { throw 'A live process command refers to the cleanup candidate.' }
        $nativeItem = Get-Item -LiteralPath $entry.path -Force
        if ($nativeItem.PSIsContainer -or ($nativeItem.Attributes -band [IO.FileAttributes]::ReparsePoint)) { throw 'Native deletion target is not an ordinary file.' }
        Remove-Item -LiteralPath $entry.path -Force -Confirm:$false
        if (Test-Path -LiteralPath $entry.path) { throw 'The individual file remains after deletion.' }
        $removed.Add([ordered]@{path=$entry.path;preserved_counterpart=$entry.preserved_counterpart;bytes=$entry.bytes;sha256=$entry.sha256})
        $record.logical_deleted_bytes += [long]$entry.bytes
        Save-CleanupRecord
        if ($removed.Count % 20 -eq 0) { Write-Output ('Removed ' + $removed.Count + ' verified metadata duplicates.') }
    }
    $record.status = 'deleted_pending_postflight'
    Save-CleanupRecord
    Write-Output ('Deleted ' + $removed.Count + ' files / ' + $record.logical_deleted_bytes + ' logical bytes; no directories.')
} catch {
    $record.status = 'failed_partial'
    $record.error = $_.Exception.Message
    Save-CleanupRecord
    throw
}
