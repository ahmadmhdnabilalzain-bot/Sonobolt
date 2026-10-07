# Root reviews and executes this file; preparation did not execute cleanup.
# Default invocation only preflights. -Execute enables the authorized fixed scope.
param([switch]$Execute)
Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
$taskRoot = 'C:\Users\Opera\Projects\DJAI'
$taskManifestPath = Join-Path $taskRoot '.runtime\cleanup-allowlist-20261007.json'
$taskManifestSha = '518b2f7709618ed2d5e29b31827b57ecbabd65ce9e150eb9860cb56ebbc95d61'
$taskSnapshot = 'b996fc7296135b7c74cffacb7d992c6dbfb1c80a'
$taskHelper = Join-Path $taskRoot '.runtime\cleanup-readonly-validate.py'
$taskHelperSha = '70f132fa2647b402f457ce854aac26e7b97892776068fd892157d714ceab4a42'
$taskPython = 'C:\jcad-ci\toolcache\Python\3.11.9\x64\python.exe'
$taskAllowlist = @(
    '.pytest_cache', 'tests/__pycache__', 'src/djai/__pycache__',
    '.runtime/loop-test-temp', '.runtime/pulse-test-temp',
    '.runtime/pytest-cut-boundaries', '.runtime/pytest-render-audit',
    '.runtime/pytest-turbo-probe-worker', '.runtime/pytest-turbo-probe-worker-final',
    '.runtime/staged-auto-analysis', '.runtime/staged-job-integrity', '.runtime/staged-r6',
    '.runtime/staged-scratch', '.runtime/staged-structure', '.runtime/staged-techniques',
    '.runtime/staged-truepeak', '.runtime/staged-verification', '.runtime/staged-worker-lifecycle',
    '.runtime/cloud-reports/publication-receipts-bundle',
    '.runtime/cloud-sync-2b1af5f.bundle', '.runtime/cloud-sync-4cc3dc1.bundle',
    '.runtime/cloud-sync-b735c7b.bundle', '.runtime/cloud-sync-dd17461.bundle'
)

function Get-TaskPhysicalItem([string]$Path) {
    $taskFull = [IO.Path]::GetFullPath($Path)
    if (-not $taskFull.StartsWith($taskRoot + '\', [StringComparison]::OrdinalIgnoreCase)) {
        throw 'Target equals the workspace root or escapes the fixed workspace.'
    }
    $taskAncestor = $taskFull
    while ($taskAncestor) {
        $taskItem = Get-Item -LiteralPath $taskAncestor -Force
        if (($taskItem.Attributes -band [IO.FileAttributes]::ReparsePoint) -ne 0) {
            throw ('Linked/reparse member or ancestor: ' + $taskAncestor)
        }
        $taskParent = [IO.Path]::GetDirectoryName($taskAncestor)
        if ($taskParent -eq $taskAncestor) { break }
        $taskAncestor = $taskParent
    }
    return Get-Item -LiteralPath $taskFull -Force
}

function Assert-TaskHash([string]$Path, [string]$Expected) {
    $taskItem = Get-TaskPhysicalItem $Path
    if ($taskItem.PSIsContainer) { throw 'Expected an ordinary file.' }
    $taskHash = (Get-FileHash -LiteralPath $Path -Algorithm SHA256).Hash.ToLowerInvariant()
    if ($taskHash -ne $Expected) { throw ('Pinned file SHA differs: ' + $Path) }
}

function Invoke-TaskValidator([string]$Mode, [string]$RelativePath = '') {
    Assert-TaskHash $taskHelper $taskHelperSha
    if ($RelativePath) {
        $taskLines = & $taskPython -B $taskHelper $Mode --path $RelativePath
    } else {
        $taskLines = & $taskPython -B $taskHelper $Mode
    }
    $taskExit = $LASTEXITCODE
    if ($taskExit -ne 0) { throw ('Read-only validator refused: ' + ($taskLines -join "`n")) }
    $taskValue = ($taskLines -join "`n") | ConvertFrom-Json
    if ($taskValue.status -ne 'complete') { throw 'Read-only validator did not complete.' }
    return $taskValue
}

function Assert-TaskMemberTree($Candidate) {
    $taskCandidatePath = [IO.Path]::GetFullPath((Join-Path $taskRoot $Candidate.relative_path))
    if ([IO.Path]::GetFullPath($Candidate.absolute_path) -ne [IO.Path]::GetFullPath($taskCandidatePath)) {
        throw 'Manifest absolute candidate differs from the fixed allowlist.'
    }
    $taskKnownFiles = [Collections.Generic.HashSet[string]]::new([StringComparer]::OrdinalIgnoreCase)
    $taskKnownDirs = [Collections.Generic.HashSet[string]]::new([StringComparer]::OrdinalIgnoreCase)
    foreach ($taskEntry in $Candidate.files) {
        $taskFull = [IO.Path]::GetFullPath((Join-Path $taskRoot $taskEntry.relative_path))
        if ($taskFull -ne $taskCandidatePath -and
            -not $taskFull.StartsWith($taskCandidatePath + '\', [StringComparison]::OrdinalIgnoreCase)) {
            throw 'Frozen file escapes its allowlisted candidate.'
        }
        if (-not $taskKnownFiles.Add($taskFull)) { throw 'Duplicate frozen file.' }
    }
    foreach ($taskEntry in $Candidate.directories) {
        $taskFull = [IO.Path]::GetFullPath((Join-Path $taskRoot $taskEntry.relative_path))
        if ($taskFull -ne $taskCandidatePath -and
            -not $taskFull.StartsWith($taskCandidatePath + '\', [StringComparison]::OrdinalIgnoreCase)) {
            throw 'Frozen directory escapes its allowlisted candidate.'
        }
        if (-not $taskKnownDirs.Add($taskFull)) { throw 'Duplicate frozen directory.' }
    }
    $taskStack = [Collections.Generic.Stack[string]]::new()
    $taskItem = Get-TaskPhysicalItem $taskCandidatePath
    $taskFileCount = 0; $taskDirCount = 0
    if ($taskItem.PSIsContainer) {
        $taskStack.Push($taskCandidatePath)
    } else {
        if (-not $taskKnownFiles.Contains($taskCandidatePath)) { throw 'Unexpected candidate file.' }
        $taskFileCount++
    }
    while ($taskStack.Count -gt 0) {
        $taskDirectory = $taskStack.Pop()
        $taskItem = Get-TaskPhysicalItem $taskDirectory
        if (-not $taskItem.PSIsContainer -or -not $taskKnownDirs.Contains($taskDirectory)) {
            throw 'Unexpected candidate directory.'
        }
        $taskDirCount++
        foreach ($taskChild in @(Get-ChildItem -LiteralPath $taskDirectory -Force)) {
            $taskItem = Get-TaskPhysicalItem $taskChild.FullName
            if ($taskItem.PSIsContainer) {
                $taskStack.Push($taskItem.FullName)
            } else {
                if (-not $taskKnownFiles.Contains($taskItem.FullName)) { throw 'Unknown candidate file.' }
                $taskFileCount++
            }
        }
    }
    if ($taskFileCount -ne $taskKnownFiles.Count -or $taskDirCount -ne $taskKnownDirs.Count) {
        throw 'Current member counts differ from the frozen tree.'
    }
}

function Get-TaskProcessMatches {
    # Limited command-fragment observation; no command lines are stored or printed.
    # This cannot prove absence of open handles or relative-path/CWD users.
    $taskMatches = [Collections.Generic.List[object]]::new()
    foreach ($taskProcess in @(Get-CimInstance Win32_Process)) {
        if ($taskProcess.ProcessId -eq $PID -or -not $taskProcess.CommandLine) { continue }
        $taskCommand = $taskProcess.CommandLine.Replace('\', '/')
        foreach ($taskRelative in $taskAllowlist) {
            if ($taskCommand.IndexOf($taskRelative, [StringComparison]::OrdinalIgnoreCase) -ge 0) {
                $taskMatches.Add([ordered]@{ pid=$taskProcess.ProcessId; parent_pid=$taskProcess.ParentProcessId;
                    name=$taskProcess.Name; matched_candidate=$taskRelative })
                break
            }
        }
    }
    return $taskMatches.ToArray()
}

$taskResultPath = Join-Path $taskRoot ('.runtime\cleanup-result-' + [Guid]::NewGuid().ToString('N') + '.json')
$taskDeleted = [Collections.Generic.List[object]]::new()
$taskResult = [ordered]@{
    schema='djai.cleanup-result.v1'; started_utc=[DateTime]::UtcNow.ToString('o');
    snapshot=$taskSnapshot; manifest_sha256=$taskManifestSha; helper_sha256=$taskHelperSha;
    execute_requested=[bool]$Execute; status='preflight_pending'; logical_deleted_bytes=[long]0;
    deleted_paths=$taskDeleted; preflight=$null; postflight=$null; process_matches=@();
    error=$null; failed_path=$null; remaining_candidates=@();
    limits='Fixed 23-path scope; no recursive removal. Command-line checks exclude unobserved CWD/open-handle users.'
}
$taskCode = 1
try {
    Assert-TaskHash $taskManifestPath $taskManifestSha
    Assert-TaskHash $taskHelper $taskHelperSha
    if (-not (Get-Item -LiteralPath $taskPython -Force)) { throw 'Required stdlib interpreter is unavailable.' }
    $taskManifest = [IO.File]::ReadAllText($taskManifestPath) | ConvertFrom-Json
    $taskRows = @($taskManifest.candidates)
    if ($taskRows.Count -ne 23) { throw 'Candidate count is not 23.' }
    $taskSeen = [Collections.Generic.HashSet[string]]::new([StringComparer]::Ordinal)
    foreach ($taskRow in $taskRows) {
        if ($taskAllowlist -cnotcontains $taskRow.relative_path -or
            -not $taskSeen.Add($taskRow.relative_path) -or
            -not $taskRow.eligible_after_prerequisites -or @($taskRow.unknown_extras).Count -ne 0) {
            throw 'Manifest contains a duplicate, unapproved or unresolved candidate.'
        }
        Assert-TaskMemberTree $taskRow
    }
    # EVERY native tree + all frozen stat/hash + committed preservation checks
    # complete before the first removal. No blanket clean-worktree requirement.
    $taskResult.preflight = Invoke-TaskValidator 'preflight'
    $taskResult.process_matches = @(Get-TaskProcessMatches)
    if ($taskResult.process_matches.Count -ne 0) { throw 'A command references a cleanup candidate; retained all targets.' }
    if (-not $Execute) {
        $taskResult.status = 'preflight_complete_no_deletion'
        $taskCode = 0
    } else {
        foreach ($taskRow in $taskRows) {
            # A candidate acquiring any extra member after global preflight is retained.
            Assert-TaskMemberTree $taskRow
            foreach ($taskEntry in $taskRow.files) {
                $taskPath = Join-Path $taskRoot $taskEntry.relative_path
                $taskResult.failed_path = $taskPath
                $null = Invoke-TaskValidator 'file' $taskEntry.relative_path
                $taskItem = Get-TaskPhysicalItem $taskPath
                if ($taskItem.PSIsContainer -or $taskItem.Length -ne $taskEntry.bytes) { throw 'File shape changed.' }
                Assert-TaskHash $taskPath $taskEntry.sha256
                # Native PowerShell only; individual exact file, never -Recurse.
                Remove-Item -LiteralPath $taskPath -Force
                $taskDeleted.Add([ordered]@{ path=$taskPath; kind='file'; bytes=[long]$taskEntry.bytes })
                $taskResult.logical_deleted_bytes += [long]$taskEntry.bytes
            }
            $taskDirectories = @($taskRow.directories | Sort-Object { $_.relative_path.Split('/').Count } -Descending)
            foreach ($taskEntry in $taskDirectories) {
                $taskPath = Join-Path $taskRoot $taskEntry.relative_path
                $taskResult.failed_path = $taskPath
                $null = Invoke-TaskValidator 'directory' $taskEntry.relative_path
                $taskItem = Get-TaskPhysicalItem $taskPath
                if (-not $taskItem.PSIsContainer -or @(Get-ChildItem -LiteralPath $taskPath -Force).Count -ne 0) {
                    throw 'Directory changed or is not empty; retained it.'
                }
                Remove-Item -LiteralPath $taskPath -Force
                $taskDeleted.Add([ordered]@{ path=$taskPath; kind='empty_directory'; bytes=[long]0 })
            }
        }
        $taskResult.postflight = Invoke-TaskValidator 'postflight'
        foreach ($taskRelative in $taskAllowlist) {
            $taskPath = Join-Path $taskRoot $taskRelative
            if ([IO.File]::Exists($taskPath) -or [IO.Directory]::Exists($taskPath) -or
                (Get-Item -LiteralPath $taskPath -Force -ErrorAction SilentlyContinue)) {
                throw 'An allowlisted target remains or was replaced after removal.'
            }
        }
        if ($taskResult.logical_deleted_bytes -ne 166294318) { throw 'Logical removal byte sum differs.' }
        $taskResult.failed_path = $null
        $taskResult.status = 'complete'
        $taskCode = 0
    }
} catch {
    $taskResult.status = 'failed_or_partial'
    $taskResult.error = $_.Exception.Message
    # Do not broaden cleanup or delete replacements after any refusal/failure.
    $taskRemaining = [Collections.Generic.List[string]]::new()
    foreach ($taskRelative in $taskAllowlist) {
        $taskPath = Join-Path $taskRoot $taskRelative
        if (Get-Item -LiteralPath $taskPath -Force -ErrorAction SilentlyContinue) { $taskRemaining.Add($taskPath) }
    }
    $taskResult.remaining_candidates = $taskRemaining.ToArray()
} finally {
    $taskResult['finished_utc'] = [DateTime]::UtcNow.ToString('o')
    # The result is outside every deletion target and always keeps the primary error.
    try {
        $null = Get-TaskPhysicalItem (Join-Path $taskRoot '.runtime')
        $taskBytes = [Text.UTF8Encoding]::new($false).GetBytes(($taskResult | ConvertTo-Json -Depth 12))
        $taskStream = [IO.FileStream]::new($taskResultPath, [IO.FileMode]::CreateNew,
            [IO.FileAccess]::Write, [IO.FileShare]::None)
        try { $taskStream.Write($taskBytes, 0, $taskBytes.Length); $taskStream.Flush() } finally { $taskStream.Dispose() }
    } catch {
        Write-Output ('Could not persist cleanup result: ' + $_.Exception.Message)
        $taskCode = 1
    }
    Write-Output ($taskResultPath)
    Write-Output ('status=' + $taskResult.status + '; logical_deleted_bytes=' + $taskResult.logical_deleted_bytes)
}
exit $taskCode
