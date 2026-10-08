# Preparation does not execute deletion. Root reviews and invokes this fixed packet.
param([switch]$Execute)
Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
$taskRoot = 'C:\Users\Opera\Projects\DJAI'
$taskMetadataRoot = Join-Path $taskRoot '.runtime\cloud-reports'
$taskPacketRoot = Join-Path $taskRoot '.runtime\cleanup-post4fede'
$taskPlanPath = Join-Path $taskPacketRoot 'read-only-allowlist.json'
$taskPlanHash = 'c430c539a8d7c7da443966ccfaa86a31523a0e5d5386b5588fc131218283840f'
$taskValidator = Join-Path $taskPacketRoot 'validate_cleanup.py'
$taskValidatorHash = '05455effe08e91c02c5fe0cc49066d0d697c2a1ea0f1a2441bbb6d351ad4ae03'
$taskPython = 'C:\jcad-ci\toolcache\Python\3.11.9\x64\python.exe'
$taskCommit = '4fede71aaa46b19e81be8336c9481a3c019e14a4'

function Get-TaskCanonicalPath([string]$Value) {
    if ($Value.IndexOfAny([char[]]@([char]0,[char]10,[char]13)) -ge 0 -or
        $Value -notmatch '^[Cc]:[\\/]' -or $Value -match '(^|[\\/])\.\.([\\/]|$)') {
        throw 'Only absolute fixed-drive paths without traversal are allowed.'
    }
    # Normalize doubled separators in protected plan strings before native lookup.
    $taskValue = $Value.Replace('/', '\') -replace '\\+', '\'
    if ($taskValue.Substring(2).Contains(':')) { throw 'Alternate data streams are not allowed.' }
    return [IO.Path]::GetFullPath($taskValue)
}

function Get-TaskPhysicalFile([string]$Path) {
    $taskFull = Get-TaskCanonicalPath $Path
    $taskCurrent = $taskFull
    $taskFirst = $true
    while ($taskCurrent) {
        $taskItem = Get-Item -LiteralPath $taskCurrent -Force
        if (($taskItem.Attributes -band [IO.FileAttributes]::ReparsePoint) -ne 0 -or
            ($taskFirst -and $taskItem.PSIsContainer) -or
            (-not $taskFirst -and -not $taskItem.PSIsContainer)) {
            throw ('A physical file/ancestor check failed: ' + $taskCurrent)
        }
        $taskFirst = $false
        $taskParent = [IO.Path]::GetDirectoryName($taskCurrent)
        if ($taskParent -eq $taskCurrent) { break }
        $taskCurrent = $taskParent
    }
    return Get-Item -LiteralPath $taskFull -Force
}

function Assert-TaskPin([string]$Path, [string]$Hash) {
    $null = Get-TaskPhysicalFile $Path
    if ((Get-FileHash -LiteralPath $Path -Algorithm SHA256).Hash.ToLowerInvariant() -ne $Hash) {
        throw ('Fixed source/plan pin differs: ' + $Path)
    }
}

function Invoke-TaskCheck([string]$Mode, [string]$Path = '') {
    Assert-TaskPin $taskPlanPath $taskPlanHash
    Assert-TaskPin $taskValidator $taskValidatorHash
    if ($Path) { $taskLines = & $taskPython -B $taskValidator $Mode --path $Path }
    else { $taskLines = & $taskPython -B $taskValidator $Mode }
    $taskExit = $LASTEXITCODE
    if ($taskExit -ne 0) { throw ('Fixed read-only validation refused: ' + ($taskLines -join "`n")) }
    $taskValue = ($taskLines -join "`n") | ConvertFrom-Json
    if ($taskValue.status -ne 'complete_read_only' -or $taskValue.mode -ne $Mode -or
        $taskValue.published_commit -ne $taskCommit -or $taskValue.plan_sha256 -ne $taskPlanHash -or
        $taskValue.directory_allowance -ne 0 -or $taskValue.deletion_executed -ne $false -or
        @($taskValue.retained_files).Count -ne 27) { throw 'Read-only validation contract differs.' }
    return $taskValue
}

function Get-TaskProcessMatches([string[]]$Paths) {
    $taskMatches = [Collections.Generic.List[object]]::new()
    foreach ($taskProcess in @(Get-CimInstance Win32_Process)) {
        if ($taskProcess.ProcessId -eq $PID -or -not $taskProcess.CommandLine) { continue }
        $taskCommand = $taskProcess.CommandLine.Replace('\', '/') -replace '/+', '/'
        foreach ($taskPath in $Paths) {
            $taskFullFragment = $taskPath.Replace('\', '/')
            $taskRelativeFragment = $taskFullFragment.Substring($taskRoot.Length + 1)
            if ($taskCommand.IndexOf($taskFullFragment,[StringComparison]::OrdinalIgnoreCase) -ge 0 -or
                $taskCommand.IndexOf($taskRelativeFragment,[StringComparison]::OrdinalIgnoreCase) -ge 0) {
                $taskMatches.Add([ordered]@{pid=$taskProcess.ProcessId; parent_pid=$taskProcess.ParentProcessId;
                    name=$taskProcess.Name; matched_candidate=$taskPath})
                break
            }
        }
    }
    # No command lines are returned or persisted. This cannot observe all CWD/open-handle users.
    return $taskMatches.ToArray()
}

$taskDeleted = [Collections.Generic.List[object]]::new()
$taskChecks = [Collections.Generic.List[object]]::new()
$taskResultPath = Join-Path $taskPacketRoot ('execution-' + [Guid]::NewGuid().ToString('N') + '.json')
$taskResult = [ordered]@{schema='djai.post4fede-metadata-cleanup.v1'; status='preflight_pending';
    published_commit=$taskCommit; plan_sha256=$taskPlanHash; validator_sha256=$taskValidatorHash;
    started_utc=[DateTime]::UtcNow.ToString('o'); execute_requested=[bool]$Execute;
    directory_allowance=0; candidate_allowance=54; logical_deleted_bytes=[long]0;
    deleted_files=$taskDeleted; per_file_checks=$taskChecks; preflight=$null; postflight=$null;
    process_matches=@(); failed_path=$null; primary_error=$null;
    limitations='Sampled command-path matches do not prove absence of every CWD/open-handle user. Per-file rechecks do not provide filesystem transaction isolation.'}
$taskCode = 1
try {
    Assert-TaskPin $taskPlanPath $taskPlanHash
    Assert-TaskPin $taskValidator $taskValidatorHash
    $null = Get-TaskPhysicalFile $taskPython
    # The pinned 66,114-byte immutable plan only. No arbitrary current-path adoption.
    $taskStream = [IO.File]::OpenRead($taskPlanPath)
    try {
        $taskBuffer = [byte[]]::new(66115)
        $taskRead = 0
        while ($taskRead -lt $taskBuffer.Length) {
            $taskN = $taskStream.Read($taskBuffer,$taskRead,$taskBuffer.Length-$taskRead)
            if ($taskN -eq 0) { break }
            $taskRead += $taskN
        }
    } finally { $taskStream.Dispose() }
    if ($taskRead -ne 66114) { throw 'Pinned plan size changed during bounded read.' }
    $taskSha = [Security.Cryptography.SHA256]::Create()
    try { $taskReadHash = [BitConverter]::ToString($taskSha.ComputeHash($taskBuffer,0,$taskRead)).Replace('-','').ToLowerInvariant() }
    finally { $taskSha.Dispose() }
    if ($taskReadHash -ne $taskPlanHash) { throw 'Pinned plan bytes changed before parsing.' }
    $taskPlan = [Text.Encoding]::UTF8.GetString($taskBuffer,0,$taskRead) | ConvertFrom-Json
    $taskRows = @($taskPlan.candidate_files)
    if ($taskRows.Count -ne 54 -or @($taskPlan.retained_files).Count -ne 27 -or
        @($taskPlan.directories_allowed_for_deletion).Count -ne 0 -or
        $taskPlan.candidate_logical_bytes -ne 6991596 -or $taskPlan.published_commit -ne $taskCommit) {
        throw 'Only the exact new 54-file/zero-directory packet is accepted.'
    }
    $taskPaths = [Collections.Generic.List[string]]::new()
    $taskSeen = [Collections.Generic.HashSet[string]]::new([StringComparer]::OrdinalIgnoreCase)
    foreach ($taskRow in $taskRows) {
        $taskPath = Get-TaskCanonicalPath $taskRow.path
        if (-not $taskPath.StartsWith($taskMetadataRoot+'\',[StringComparison]::OrdinalIgnoreCase) -or
            -not $taskSeen.Add($taskPath)) { throw 'Candidate escaped metadata root or is duplicate.' }
        $taskPaths.Add($taskPath)
    }
    $taskResult.preflight = Invoke-TaskCheck 'preflight'
    if (@($taskResult.preflight.candidates).Count -ne 54) { throw 'Incomplete global preflight.' }
    $taskResult.process_matches = @(Get-TaskProcessMatches ($taskPaths.ToArray()))
    if ($taskResult.process_matches.Count -ne 0) { throw 'Observed process references a candidate; all targets retained.' }
    if (-not $Execute) {
        $taskResult.status = 'preflight_complete_no_deletion'
        $taskCode = 0
    } else {
        foreach ($taskRow in $taskRows) {
            $taskPath = Get-TaskCanonicalPath $taskRow.path
            $taskResult.failed_path = $taskPath
            $taskResult.process_matches = @(Get-TaskProcessMatches @($taskPath))
            if ($taskResult.process_matches.Count -ne 0) { throw 'Observed process references this candidate; retained it.' }
            $taskCheck = Invoke-TaskCheck 'check-one' $taskPath
            if (@($taskCheck.candidates).Count -ne 1 -or
                (Get-TaskCanonicalPath $taskCheck.candidates[0].path) -ne $taskPath) {
                throw 'Fresh validator did not return this exact canonical candidate.'
            }
            $taskChecks.Add($taskCheck)
            # Re-evaluate confinement and physical ancestry immediately before native deletion.
            $taskPath = Get-TaskCanonicalPath $taskPath
            if (-not $taskPath.StartsWith($taskMetadataRoot+'\',[StringComparison]::OrdinalIgnoreCase)) {
                throw 'Validated candidate escaped fixed metadata root.'
            }
            $taskItem = Get-TaskPhysicalFile $taskPath
            if ($taskItem.Length -ne $taskRow.bytes) { throw 'Candidate size changed after validation.' }
            Assert-TaskPin $taskPath $taskRow.sha256
            Remove-Item -LiteralPath $taskPath -Force
            if (Get-Item -LiteralPath $taskPath -Force -ErrorAction SilentlyContinue) {
                throw 'Candidate still exists or was replaced immediately after deletion.'
            }
            $taskDeleted.Add([ordered]@{path=$taskPath; bytes=[long]$taskRow.bytes})
            $taskResult.logical_deleted_bytes += [long]$taskRow.bytes
        }
        $taskResult.postflight = Invoke-TaskCheck 'postflight'
        if (@($taskResult.postflight.candidates).Count -ne 54 -or
            $taskDeleted.Count -ne 54 -or $taskResult.logical_deleted_bytes -ne 6991596) {
            throw 'Exact removal accounting/postflight differs.'
        }
        $taskResult.failed_path = $null
        $taskResult.status = 'complete'
        $taskCode = 0
    }
} catch {
    $taskResult.status = 'failed_or_partial'
    $taskResult.primary_error = $_.Exception.Message
} finally {
    $taskResult['finished_utc'] = [DateTime]::UtcNow.ToString('o')
    try {
        $null = Get-TaskPhysicalFile $taskValidator
        $taskFolder = Get-Item -LiteralPath $taskPacketRoot -Force
        if (-not $taskFolder.PSIsContainer -or ($taskFolder.Attributes -band [IO.FileAttributes]::ReparsePoint)) {
            throw 'Result directory is not physical.'
        }
        $taskBytes = [Text.UTF8Encoding]::new($false).GetBytes(($taskResult | ConvertTo-Json -Depth 16))
        $taskWriter = [IO.FileStream]::new($taskResultPath,[IO.FileMode]::CreateNew,[IO.FileAccess]::Write,[IO.FileShare]::None)
        try { $taskWriter.Write($taskBytes,0,$taskBytes.Length); $taskWriter.Flush() }
        finally { $taskWriter.Dispose() }
    } catch {
        Write-Output ('Result persistence failed; primary error retained: ' + $_.Exception.Message)
        $taskCode = 1
    }
    Write-Output $taskResultPath
    Write-Output ('status=' + $taskResult.status + '; logical_deleted_bytes=' + $taskResult.logical_deleted_bytes)
}
exit $taskCode
