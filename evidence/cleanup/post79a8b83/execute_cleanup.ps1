[CmdletBinding()]
param([switch]$Execute)
$ErrorActionPreference = 'Stop'
$projectRoot = 'C:\Users\Opera\Projects\DJAI'
$taskRoot = Join-Path $projectRoot '.runtime\cleanup-post79a8b83-preparation'
$python = Join-Path $projectRoot '.venv\Scripts\python.exe'
$validator = Join-Path $taskRoot 'validate_cleanup.py'
$validatorSha = '3d74be756cde00e8f305f5f84bdece19958c7344d1d70f50aaa46e76986949b4'
$auditPath = Join-Path $taskRoot 'AUDIT.json'
$auditSha = '122be15fc7371a211109a571c81a5c7d56245891e6c6a153a1f104e06006971e'
$allowPath = Join-Path $taskRoot 'ALLOWLIST.json'
$allowSha = '174bebcc50f2a4a28cb44579e5170fe4d8d37b2c15032168eaa1ac2ac8aade47'
$fixedRoots = @(
    (Join-Path $projectRoot '.runtime\staged-native-clock-contract'),
    (Join-Path $projectRoot '.runtime\staged-native-clock-workers'),
    (Join-Path $projectRoot '.runtime\staged-native-clock-lyric-endpoint'),
    (Join-Path $projectRoot '.runtime\staged-native-clock-endpoint-corrected'),
    (Join-Path $projectRoot '.runtime\staged-native-clock-word-boundary')
)
$runId = [guid]::NewGuid().ToString('N')
$snapshot = Join-Path $taskRoot ('preflight-' + $runId + '.json')
$ledgerPath = Join-Path $taskRoot ('ledger-' + $runId + '.jsonl')
$resultPath = Join-Path $taskRoot ('result-' + $runId + '.json')
$removed = [System.Collections.Generic.List[object]]::new()
$script:snapshotSha = $null
$script:selfSha = $null
$ledger = $null
$result = [ordered]@{
    schema='djai.cleanup-post79a8b83-result.v1';publication_commit='79a8b83dff5e92d6da90cec303467b92c8643bc4'
    status='running';execute_requested=[bool]$Execute;audit_sha256=$auditSha;allowlist_sha256=$allowSha
    validator_sha256=$validatorSha;executor_sha256=$null;preflight_path=$snapshot;preflight_sha256=$null
    ledger_path=$ledgerPath;removed_paths=$removed;removed_logical_bytes=0;directory_removal_count=0
    preflight=$null;postflight=$null;retained_postcheck=$null;error=$null;postcheck_error=$null
    acceptance_claim=$false;process_observation_scope='Local CIM command-line matches only; not an exhaustive open-handle or remote-process proof.'
}

function Assert-NativeNoLink([string]$LiteralPath) {
    if (-not [IO.Path]::IsPathRooted($LiteralPath)) {throw 'Path is not absolute.'}
    $canonical = [IO.Path]::GetFullPath($LiteralPath)
    if (-not [string]::Equals($canonical, $LiteralPath, [StringComparison]::OrdinalIgnoreCase)) {throw 'Path is not canonical.'}
    $item = Get-Item -LiteralPath $LiteralPath -Force -ErrorAction Stop
    if (($item.Attributes -band [IO.FileAttributes]::ReparsePoint) -ne 0) {throw ('Reparse leaf: ' + $LiteralPath)}
    if (-not [string]::Equals($item.FullName, $canonical, [StringComparison]::OrdinalIgnoreCase)) {throw 'Physical path spelling differs.'}
    $ancestor = [IO.Path]::GetDirectoryName($canonical)
    while ($ancestor) {
        $parent = Get-Item -LiteralPath $ancestor -Force -ErrorAction Stop
        if (-not $parent.PSIsContainer -or ($parent.Attributes -band [IO.FileAttributes]::ReparsePoint) -ne 0) {throw ('Nonphysical ancestor: ' + $ancestor)}
        $ancestor = [IO.Path]::GetDirectoryName($ancestor)
    }
    return $item
}

function Assert-Target([string]$LiteralPath, [long]$ExpectedBytes) {
    $canonical = [IO.Path]::GetFullPath($LiteralPath)
    $inside = @($fixedRoots | Where-Object {$canonical.StartsWith($_ + '\', [StringComparison]::OrdinalIgnoreCase)})
    if ($inside.Count -ne 1) {throw 'Target outside exactly one fixed staging root.'}
    $item = Assert-NativeNoLink $LiteralPath
    if ($item.PSIsContainer -or $item.Length -ne $ExpectedBytes) {throw 'Target is not the original regular-file size.'}
    return $item
}

function Assert-ControlFiles {
    foreach ($entry in @(@($validator,$validatorSha),@($auditPath,$auditSha),@($allowPath,$allowSha))) {
        Assert-NativeNoLink $entry[0] | Out-Null
        if ((Get-FileHash -LiteralPath $entry[0] -Algorithm SHA256).Hash.ToLowerInvariant() -ne $entry[1]) {throw 'Pinned cleanup control bytes changed.'}
    }
    Assert-NativeNoLink $PSCommandPath | Out-Null
    if ($script:selfSha -and (Get-FileHash -LiteralPath $PSCommandPath -Algorithm SHA256).Hash.ToLowerInvariant() -ne $script:selfSha) {throw 'Executor bytes changed after capture.'}
}

function Assert-ProcessIdle {
    $hits = [System.Collections.Generic.List[object]]::new()
    foreach ($process in @(Get-CimInstance -ClassName Win32_Process -ErrorAction Stop)) {
        if ($process.ProcessId -eq $PID -or -not $process.CommandLine) {continue}
        $command = $process.CommandLine.Replace('\','/').ToLowerInvariant()
        foreach ($root in $fixedRoots) {
            $needle = $root.Replace('\','/').ToLowerInvariant()
            if ($command.Contains($needle) -or $command.Contains([IO.Path]::GetFileName($root).ToLowerInvariant())) {
                $hits.Add([ordered]@{pid=[long]$process.ProcessId;name=[string]$process.Name});break
            }
        }
    }
    if ($hits.Count) {throw ('Observed local staging-use processes; retain files. Sanitized matches: ' + ($hits | ConvertTo-Json -Compress))}
    return [ordered]@{utc=[DateTime]::UtcNow.ToString('o');matched_process_count=0;own_pid_excluded=$PID}
}

function Invoke-Validation([string]$Mode, [string]$Target = '') {
    Assert-ControlFiles
    $arguments = @('-B',$validator,$Mode,'--snapshot',$snapshot)
    if ($Mode -ne 'preflight') {
        Assert-NativeNoLink $snapshot | Out-Null
        if ((Get-FileHash -LiteralPath $snapshot -Algorithm SHA256).Hash.ToLowerInvariant() -ne $script:snapshotSha) {throw 'Original preflight bytes changed.'}
        $arguments += @('--snapshot-sha256',$script:snapshotSha)
    }
    if ($Target) {$arguments += @('--path',$Target)}
    $output = & $python @arguments 2>&1
    if ($LASTEXITCODE -ne 0) {throw ('Read-only validator failed: ' + ($output -join [Environment]::NewLine))}
    return ($output -join [Environment]::NewLine)
}

function Append-Ledger([object]$Record) {
    $buffer = [Text.UTF8Encoding]::new($false).GetBytes(($Record | ConvertTo-Json -Depth 12 -Compress) + "`n")
    $ledger.Write($buffer,0,$buffer.Length)
    $ledger.Flush($true)
}

try {
    Set-Location -LiteralPath $projectRoot
    Assert-NativeNoLink $taskRoot | Out-Null
    Assert-NativeNoLink $python | Out-Null
    $script:selfSha = (Get-FileHash -LiteralPath $PSCommandPath -Algorithm SHA256).Hash.ToLowerInvariant()
    $result.executor_sha256 = $script:selfSha
    Assert-ControlFiles
    $audit = Get-Content -LiteralPath $auditPath -Raw | ConvertFrom-Json
    $allow = Get-Content -LiteralPath $allowPath -Raw | ConvertFrom-Json
    if ($audit.rows.Count -ne 126 -or $allow.files.Count -ne 126 -or $allow.directories.Count -ne 0 -or $audit.directories_allowed_for_deletion.Count -ne 0) {throw 'Wrong exact allowlist/count.'}
    foreach ($row in $audit.rows) {Assert-Target $row.original_path $row.bytes | Out-Null}
    $result.initial_process_observation = Assert-ProcessIdle
    $result.preflight = Invoke-Validation 'preflight'
    $script:snapshotSha = (Get-FileHash -LiteralPath $snapshot -Algorithm SHA256).Hash.ToLowerInvariant()
    $result.preflight_sha256 = $script:snapshotSha
    if ($Execute) {
        $ledger = [IO.File]::Open($ledgerPath,[IO.FileMode]::CreateNew,[IO.FileAccess]::Write,[IO.FileShare]::Read)
        Append-Ledger ([ordered]@{event='begin';utc=[DateTime]::UtcNow.ToString('o');preflight_sha256=$script:snapshotSha;candidate_count=126;directory_removal_count=0})
        foreach ($row in $audit.rows) {
            Assert-Target $row.original_path $row.bytes | Out-Null
            $processObservation = Assert-ProcessIdle
            $proof = Invoke-Validation 'check-one' $row.original_path
            Append-Ledger ([ordered]@{event='remove_intent';utc=[DateTime]::UtcNow.ToString('o');path=$row.original_path;bytes=$row.bytes;sha256=$row.sha256;process_observation=$processObservation;read_only_proof=$proof})
            # Native canonical confinement and reparse checks immediately precede the sole removal operation.
            Assert-Target $row.original_path $row.bytes | Out-Null
            Remove-Item -LiteralPath $row.original_path -Force -ErrorAction Stop
            $removed.Add([ordered]@{path=$row.original_path;bytes=$row.bytes;sha256=$row.sha256})
            $result.removed_logical_bytes += [long]$row.bytes
            Append-Ledger ([ordered]@{event='removed';utc=[DateTime]::UtcNow.ToString('o');path=$row.original_path;removed_count=$removed.Count})
        }
        $result.postflight = Invoke-Validation 'postflight'
        $result.status = 'complete_126_files_removed_archives_and_retained_verified'
        Append-Ledger ([ordered]@{event='postflight_complete';utc=[DateTime]::UtcNow.ToString('o');removed_count=$removed.Count;directory_removal_count=0})
    } else {$result.status = 'preflight_complete_no_deletion'}
} catch {
    $result.status = 'failed_or_partial'
    $result.error = $_.Exception.Message
} finally {
    if ($script:snapshotSha) {
        try {$result.retained_postcheck = Invoke-Validation 'retained'}
        catch {$result.postcheck_error=$_.Exception.Message;$result.status='failed_or_partial'}
    }
    if ($ledger) {$ledger.Dispose()}
    $result.removed_file_count = $removed.Count
    $result.completed_utc = [DateTime]::UtcNow.ToString('o')
    $stream = [IO.File]::Open($resultPath,[IO.FileMode]::CreateNew,[IO.FileAccess]::Write,[IO.FileShare]::None)
    try {
        $buffer = [Text.UTF8Encoding]::new($false).GetBytes(($result | ConvertTo-Json -Depth 16) + "`n")
        $stream.Write($buffer,0,$buffer.Length);$stream.Flush($true)
    } finally {$stream.Dispose()}
    Write-Output $resultPath
}
if ($result.status -eq 'failed_or_partial') {exit 1}
