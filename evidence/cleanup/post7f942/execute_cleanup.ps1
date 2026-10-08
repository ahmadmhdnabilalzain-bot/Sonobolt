[CmdletBinding()]
param([switch]$Execute)
$ErrorActionPreference = 'Stop'
$projectRoot = 'C:\Users\Opera\Projects\DJAI'
$taskRoot = Join-Path $projectRoot '.runtime\cleanup-post7f942'
$python = 'C:\jcad-ci\toolcache\Python\3.11.9\x64\python.exe'
$validator = Join-Path $taskRoot 'validate_cleanup.py'
$validatorSha = 'f9933b510938fa38e77a04cb88652ed35f2615c705b45290a09c2871c2363537'
$auditPath = Join-Path $taskRoot 'AUDIT.json'
$auditSha = 'bd6559b0d25225dae739798d2df171ece82c29ac98fa45a7ff39033b4a1aea27'
$runId = [guid]::NewGuid().ToString('N')
$snapshot = Join-Path $taskRoot ('preflight-' + $runId + '.json')
$resultPath = Join-Path $taskRoot ('result-' + $runId + '.json')
$removed = [System.Collections.Generic.List[object]]::new()
$result = [ordered]@{schema_version='djai.cleanup-post7f942-result.v1';status='running';execute_requested=[bool]$Execute;audit_sha256=$auditSha;validator_sha256=$validatorSha;preflight_path=$snapshot;removed_paths=$removed;removed_logical_bytes=0;directory_count=0;protected_before=$null;protected_after=$null;protected_postcheck=$null;postflight=$null;error=$null;postcheck_error=$null}
function Assert-NativeNoLink([string]$LiteralPath) {
    $item = Get-Item -LiteralPath $LiteralPath -Force
    if (($item.Attributes -band [IO.FileAttributes]::ReparsePoint) -ne 0) {throw ('Reparse point: ' + $LiteralPath)}
    $ancestor = [IO.Path]::GetDirectoryName($item.FullName)
    while ($ancestor) {
        $parentItem = Get-Item -LiteralPath $ancestor -Force
        if (($parentItem.Attributes -band [IO.FileAttributes]::ReparsePoint) -ne 0) {throw ('Reparse ancestor: ' + $ancestor)}
        $ancestor = [IO.Path]::GetDirectoryName($ancestor)
    }
    return $item
}
function Assert-ProcessIdle {
    $hits = @(Get-CimInstance Win32_Process | Where-Object {$_.CommandLine -match 'jam-alt-child-alias-(red|setup-error|green17)'})
    if ($hits.Count -ne 0) {throw ('Matching receipt-use process count: ' + $hits.Count + '; retain files.')}
}
function Invoke-Validation([string]$Mode, [string]$TargetPath = '') {
    if ((Get-FileHash -LiteralPath $validator -Algorithm SHA256).Hash.ToLowerInvariant() -ne $validatorSha) {throw 'Validator bytes changed.'}
    if ($Mode -ne 'preflight' -and (Get-FileHash -LiteralPath $snapshot -Algorithm SHA256).Hash.ToLowerInvariant() -ne $script:snapshotSha) {throw 'Preflight snapshot bytes changed.'}
    $arguments = @('-B', $validator, $Mode, '--snapshot', $snapshot)
    if ($TargetPath) {$arguments += @('--path', $TargetPath)}
    $output = & $python @arguments 2>&1
    if ($LASTEXITCODE -ne 0) {throw ('Read-only validation failed: ' + ($output -join [Environment]::NewLine))}
    return ($output -join [Environment]::NewLine)
}
try {
    Set-Location -LiteralPath $projectRoot
    Assert-NativeNoLink $auditPath | Out-Null
    Assert-NativeNoLink $validator | Out-Null
    if ((Get-FileHash -LiteralPath $auditPath -Algorithm SHA256).Hash.ToLowerInvariant() -ne $auditSha) {throw 'Audit bytes changed.'}
    $audit = Get-Content -LiteralPath $auditPath -Raw | ConvertFrom-Json
    if ($audit.rows.Count -ne 12 -or $audit.directory_allowance -ne 0) {throw 'Unexpected allowlist shape.'}
    foreach ($row in $audit.rows) {Assert-NativeNoLink $row.original_path | Out-Null; Assert-NativeNoLink $row.preserved_counterpart | Out-Null}
    Assert-ProcessIdle
    $result.preflight = Invoke-Validation 'preflight'
    $script:snapshotSha = (Get-FileHash -LiteralPath $snapshot -Algorithm SHA256).Hash.ToLowerInvariant()
    $state = Get-Content -LiteralPath $snapshot -Raw | ConvertFrom-Json
    $result.protected_before = $state.protected
    if ($Execute) {
        foreach ($row in $audit.rows) {
            Invoke-Validation 'file' $row.original_path | Out-Null
            $item = Assert-NativeNoLink $row.original_path
            if ($item.PSIsContainer -or $item.Length -ne $row.bytes) {throw 'Target geometry changed.'}
            Assert-ProcessIdle
            Remove-Item -LiteralPath $row.original_path -Force -ErrorAction Stop
            $removed.Add([ordered]@{path=$row.original_path;bytes=$row.bytes;sha256=$row.sha256})
            $result.removed_logical_bytes += [long]$row.bytes
        }
        $result.postflight = Invoke-Validation 'postflight'
        $result.status = 'complete'
    } else {$result.status = 'preflight_complete_no_deletion'}
} catch {
    $result.status = 'failed_or_partial'
    $result.error = $_.Exception.Message
} finally {
    if ($script:snapshotSha) {
        try {
            $result.protected_postcheck = Invoke-Validation 'protected'
            $result.protected_after = $state.protected
        } catch {
            $result.postcheck_error = $_.Exception.Message
            if ($result.status -ne 'failed_or_partial') {$result.status = 'failed_or_partial';$result.error = 'Protected/counterpart postcheck failed.'}
        }
    }
    $result.removed_file_count = $removed.Count
    $result.completed_utc = [DateTime]::UtcNow.ToString('o')
    $json = $result | ConvertTo-Json -Depth 20
    $stream = [IO.File]::Open($resultPath, [IO.FileMode]::CreateNew, [IO.FileAccess]::Write, [IO.FileShare]::None)
    try {$buffer = [Text.UTF8Encoding]::new($false).GetBytes($json + [Environment]::NewLine);$stream.Write($buffer,0,$buffer.Length)} finally {$stream.Dispose()}
    Write-Output $resultPath
}
if ($result.status -eq 'failed_or_partial') {exit 1}
