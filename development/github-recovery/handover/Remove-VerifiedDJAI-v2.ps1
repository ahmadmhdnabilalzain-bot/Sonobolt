param(
    [Parameter(Mandatory=$true)][string]$Plan,
    [Parameter(Mandatory=$true)][string]$PlanSha256,
    [Parameter(Mandatory=$true)][string]$Receipt
)
$ErrorActionPreference = 'Stop'
$project = [IO.Path]::GetFullPath('C:\Users\Opera\Projects\DJAI')
$separator = [IO.Path]::DirectorySeparatorChar
$projectPrefix = $project + $separator
$rebuildable = @('.venv', '.pytest_cache', '.pytest-tmp')
$allowedExtensions = @('.py','.pyi','.js','.ts','.tsx','.yml','.yaml','.toml','.md','.ps1','.sh','.bat','.cmd','.css','.html','.c','.h','.cpp','.hpp','.rs','.go','.sql','.ini','.cfg','.patch','.diff','.json','.xml','.txt','.csv','.log','.stdout','.stderr')

function Assert-NoReparse([string]$Path) {
    $resolved = [IO.Path]::GetFullPath($Path)
    $itemPath = $resolved
    while ($itemPath) {
        try { $item = Get-Item -LiteralPath $itemPath -Force -ErrorAction Stop }
        catch [System.Management.Automation.ItemNotFoundException] { $item = $null }
        if ($item -and ($item.Attributes -band [IO.FileAttributes]::ReparsePoint)) { throw 'link_or_reparse_path' }
        $parent = [IO.Directory]::GetParent($itemPath)
        if ($null -eq $parent) { break }
        $itemPath = $parent.FullName
    }
    return $resolved
}

function Project-Path([string]$Relative) {
    if (-not $Relative -or $Relative.Contains('\') -or $Relative.Contains(':')) { throw 'invalid_relative_path' }
    foreach ($part in $Relative.Split('/')) {
        if (-not $part -or $part -eq '.' -or $part -eq '..' -or $part.TrimEnd(' ','.') -ne $part) { throw 'invalid_relative_path' }
    }
    $path = Assert-NoReparse ([IO.Path]::Combine($project, $Relative.Replace('/', $separator)))
    if (-not $path.StartsWith($projectPrefix,[StringComparison]::OrdinalIgnoreCase)) { throw 'outside_explicit_project' }
    return $path
}

function Identity-Matches([string]$Path, $Row) {
    $null = Assert-NoReparse $Path
    $before = Get-Item -LiteralPath $Path -Force
    if ($before.PSIsContainer -or $before.Length -ne [long]$Row.bytes) { return $false }
    $sha = (Get-FileHash -LiteralPath $Path -Algorithm SHA256).Hash.ToLowerInvariant()
    $after = Get-Item -LiteralPath $Path -Force
    $null = Assert-NoReparse $Path
    return ($sha -ceq $Row.sha256 -and $before.Length -eq $after.Length -and $before.LastWriteTimeUtc.Ticks -eq $after.LastWriteTimeUtc.Ticks)
}

function Active-References([string[]]$Targets) {
    $found = [Collections.Generic.List[object]]::new()
    foreach ($process in Get-CimInstance Win32_Process) {
        foreach ($target in $Targets) {
            if (($process.ExecutablePath -and $process.ExecutablePath.IndexOf($target,[StringComparison]::OrdinalIgnoreCase) -ge 0) -or
                ($process.CommandLine -and $process.CommandLine.IndexOf($target,[StringComparison]::OrdinalIgnoreCase) -ge 0)) {
                $found.Add(@{ PID=$process.ProcessId; Name=$process.Name; Target=$target; CommandLineOmitted=$true })
            }
        }
    }
    return $found.ToArray()
}

$planPath = Assert-NoReparse $Plan
$receiptPath = Assert-NoReparse $Receipt
if (Test-Path -LiteralPath $receiptPath) { throw 'receipt_must_be_fresh' }
if (-not (Get-Item -LiteralPath ([IO.Path]::GetDirectoryName($receiptPath)) -Force).PSIsContainer) { throw 'receipt_parent_missing' }
if ((Get-FileHash -LiteralPath $planPath -Algorithm SHA256).Hash.ToLowerInvariant() -cne $PlanSha256) { throw 'plan_pin_mismatch' }
$data = Get-Content -LiteralPath $planPath -Raw | ConvertFrom-Json
if ($data.schema -cne 'djai-verified-narrow-cleanup-v1' -or [IO.Path]::GetFullPath($data.project_root) -ine $project) { throw 'wrong_cleanup_schema_or_root' }
foreach ($property in $data.inputs.PSObject.Properties) {
    $inputRow = $property.Value
    if (-not (Identity-Matches $inputRow.path $inputRow)) { throw 'input_changed_before_cleanup' }
}
$preservation = Get-Content -LiteralPath $data.inputs.preservation.path -Raw | ConvertFrom-Json -DateKind String
$age = ([DateTimeOffset]::UtcNow - [DateTimeOffset]::Parse($preservation.verified_utc)).TotalSeconds
if ($age -lt 0 -or $age -gt 1800 -or $preservation.status -cne 'verified_durable_github_recovery' -or $preservation.cloud_utility_status -cne 'passed' -or $preservation.source_zip_sha256 -cne $preservation.source_zip_download_readback_sha256) { throw 'durable_preservation_not_fresh' }
$paths = [Collections.Generic.List[string]]::new()
$seen = @{}
foreach ($row in $data.files) {
    $path = Project-Path $row.path
    if ($seen.ContainsKey($path.ToLowerInvariant())) { throw 'duplicate_cleanup_target' }
    $seen[$path.ToLowerInvariant()] = $true
    if (-not $row.path.StartsWith('.runtime/',[StringComparison]::Ordinal) -or $row.path -match '(^|/)(\.git|\.venv|models|node_modules|secrets|credentials)(/|$)' -or $path -ieq $planPath -or $path -ieq $receiptPath) { throw 'forbidden_file_target' }
    if ($row.category -ceq 'published_exact_source_duplicate') {
        $extension = [IO.Path]::GetExtension($path).ToLowerInvariant()
        $leaf = [IO.Path]::GetFileName($path).ToLowerInvariant()
        if ($extension -notin $allowedExtensions -and $leaf -notin @('license','copying','notice','copyright','dockerfile','makefile')) { throw 'unselected_file_type' }
    } elseif ($row.category -ceq 'published_head_source_bundle') {
        if ([IO.Path]::GetExtension($path) -ine '.bundle') { throw 'unexpected_bundle_type' }
    } else { throw 'unexpected_cleanup_category' }
    $paths.Add($path)
}
foreach ($tree in $data.rebuildable_subtrees) {
    if ([string]$tree.path -notin $rebuildable) { throw 'unexpected_recursive_target' }
    $null = Project-Path $tree.path
    foreach ($row in $tree.files) {
        if (-not $row.path.StartsWith(([string]$tree.path + '/'),[StringComparison]::Ordinal)) { throw 'subtree_child_escape' }
        $null = Project-Path $row.path
    }
}
# Reserve a durable receipt before any deletion; a terminated process leaves an
# explicit incomplete marker instead of silently losing the cleanup record.
$encoding = [Text.UTF8Encoding]::new($false)
$stream = [IO.File]::Open($receiptPath,[IO.FileMode]::CreateNew,[IO.FileAccess]::Write,[IO.FileShare]::Read)
$initial = $encoding.GetBytes('{"schema":"djai-narrow-cleanup-receipt-v1","status":"incomplete_cleanup_started"}')
$stream.Write($initial,0,$initial.Length); $stream.Flush($true)
$active = @(Active-References ($paths.ToArray()))
$results = [Collections.Generic.List[object]]::new()
$logicalDeleted = 0L
foreach ($row in $data.files) {
    $path = Project-Path $row.path
    $status = 'retained'
    $reason = 'identity_or_activity_guard'
    try {
        if (@($active | Where-Object { $_.Target -ieq $path }).Count) { throw 'active_process_reference' }
        if (-not (Identity-Matches $path $row)) { throw 'fresh_identity_mismatch' }
        Remove-Item -LiteralPath $path -Force -ErrorAction Stop
        try { $null = Get-Item -LiteralPath $path -Force -ErrorAction Stop; throw 'post_delete_still_present' }
        catch [System.Management.Automation.ItemNotFoundException] { }
        $status = 'deleted'; $reason = 'verified_absent'; $logicalDeleted += [long]$row.bytes
    } catch { $reason = if ($_.Exception.Message -match '^[a-z_]+$') { $_.Exception.Message } else { 'guard_or_filesystem_failure' }; }
    $results.Add(@{ path=$row.path; bytes=[long]$row.bytes; status=$status; reason=$reason })
}
foreach ($tree in $data.rebuildable_subtrees) {
    $name = [string]$tree.path
    if ($name -notin $rebuildable) { throw 'unexpected_recursive_target' }
    $path = Project-Path $name
    $status = 'retained'; $reason = 'subtree_guard_failure'
    $attempted = $false
    try {
        if (@(Active-References @($path)).Count) { throw 'active_rebuildable_reference' }
        $observedFiles = [Collections.Generic.List[string]]::new()
        $observedDirs = [Collections.Generic.List[string]]::new(); $observedDirs.Add($name)
        $queue = [Collections.Generic.Queue[string]]::new(); $queue.Enqueue($path)
        while ($queue.Count) {
            $directory = $queue.Dequeue(); $null = Assert-NoReparse $directory
            foreach ($child in Get-ChildItem -LiteralPath $directory -Force) {
                $null = Assert-NoReparse $child.FullName
                $relative = $child.FullName.Substring($projectPrefix.Length).Replace('\','/')
                if ($child.PSIsContainer) { $observedDirs.Add($relative); $queue.Enqueue($child.FullName) }
                else { $observedFiles.Add($relative) }
            }
        }
        $expectedFiles = @($tree.files | ForEach-Object { $_.path })
        if (@(Compare-Object ($observedFiles | Sort-Object) ($expectedFiles | Sort-Object)).Count -or @(Compare-Object ($observedDirs | Sort-Object) ($tree.directories | Sort-Object)).Count) { throw 'subtree_changed' }
        foreach ($row in $tree.files) { if (-not (Identity-Matches (Project-Path $row.path) $row)) { throw 'subtree_identity_changed' } }
        $null = Assert-NoReparse $path
        if ([IO.Path]::GetDirectoryName($path) -ine $project -or [IO.Path]::GetFileName($path) -notin $rebuildable) { throw 'recursive_target_resolution_failed' }
        $attempted = $true
        Remove-Item -LiteralPath $path -Recurse -Force -ErrorAction Stop
        try { $null = Get-Item -LiteralPath $path -Force -ErrorAction Stop; throw 'post_delete_still_present' }
        catch [System.Management.Automation.ItemNotFoundException] { }
        $status='deleted'; $reason='verified_absent'
    } catch { $reason=if ($_.Exception.Message -match '^[a-z_]+$') { $_.Exception.Message } else { 'guard_or_filesystem_failure' } }
    # Account for partial filesystem failure one planned file at a time.
    $treeDeleted = 0L
    foreach ($row in $tree.files) {
        $fileStatus = 'retained'; $fileReason = 'still_present_or_guarded'
        try {
            if ($attempted) {
                $filePath = Project-Path $row.path
                try { $null = Get-Item -LiteralPath $filePath -Force -ErrorAction Stop }
                catch [System.Management.Automation.ItemNotFoundException] { $fileStatus='deleted'; $fileReason='verified_absent'; $treeDeleted += [long]$row.bytes }
            } else { $fileReason='subtree_removal_not_attempted' }
        } catch { $fileReason='post_delete_path_guard_failed' }
        $results.Add(@{ path=$row.path; bytes=[long]$row.bytes; status=$fileStatus; reason=$fileReason; rebuildable_parent=$name })
    }
    $logicalDeleted += $treeDeleted
    $results.Add(@{ path=$name; bytes=[long]$tree.bytes; status=$status; reason=$reason; recursive_exact_subtree=$true; directory_summary_only=$true; logical_deleted_child_bytes=$treeDeleted })
}
$report = @{ schema='djai-narrow-cleanup-receipt-v1'; completed_utc=[DateTime]::UtcNow.ToString('o'); plan_sha256=$PlanSha256; results=$results.ToArray(); logical_deleted_bytes=$logicalDeleted; physical_reclaimed_bytes_measured=$false; process_snapshot=@($active); command_lines_logged=$false; original_media_models_external_bases_and_git_databases_not_selected=$true }
$raw = $report | ConvertTo-Json -Depth 12
try { $bytes=$encoding.GetBytes($raw); $stream.Position=0; $stream.SetLength(0); $stream.Write($bytes,0,$bytes.Length); $stream.Flush($true) } finally { $stream.Dispose() }
@{ receipt=$receiptPath; sha256=(Get-FileHash -LiteralPath $receiptPath -Algorithm SHA256).Hash.ToLowerInvariant(); logical_deleted_bytes=$logicalDeleted; deleted=@($results | Where-Object status -eq 'deleted').Count; retained=@($results | Where-Object status -ne 'deleted').Count } | ConvertTo-Json
