$ErrorActionPreference = 'Stop'
$taskRoot = 'C:\Users\Opera\Projects\DJAI'
$taskPacket = Join-Path $taskRoot '.runtime\cleanup-postf058-preparation'
$taskPython = 'C:\Users\Opera\AppData\Local\Python\pythoncore-3.14-64\python.exe'
if (Test-Path -LiteralPath (Join-Path $taskPacket 'ROOT-PREFLIGHT.json')) { throw 'One-use cleanup already started; never replay.' }
& $taskPython -B (Join-Path $taskPacket 'root_validate.py') pre
if ($LASTEXITCODE -ne 0) { throw 'Original-bound preflight failed; no deletion.' }
$taskAllow = Get-Content -LiteralPath (Join-Path $taskPacket 'DELETE-ALLOWLIST.json') -Raw | ConvertFrom-Json
if ($taskAllow.count -ne 31 -or $taskAllow.logical_bytes -ne 452303) { throw 'Unexpected allowlist size.' }
$taskDeleted = @()
try {
foreach ($taskRow in $taskAllow.files) {
    $taskItem = Get-Item -LiteralPath $taskRow.path -Force
    $taskResolved = (Resolve-Path -LiteralPath $taskRow.path).ProviderPath
    $taskAllowed = @($taskAllow.source_roots | Where-Object { $taskResolved.StartsWith($_ + '\', [StringComparison]::OrdinalIgnoreCase) })
    if ($taskAllowed.Count -ne 1 -or $taskResolved -cne $taskRow.path -or $taskItem.PSIsContainer) { throw 'Path outside exact physical allowlist.' }
    if (($taskItem.Attributes -band [IO.FileAttributes]::ReparsePoint) -ne 0) { throw 'Aliased path.' }
    if ($taskItem.Length -ne $taskRow.bytes -or (Get-FileHash -LiteralPath $taskRow.path -Algorithm SHA256).Hash.ToLowerInvariant() -cne $taskRow.sha256) { throw 'Source bytes changed.' }
    & $taskPython -B (Join-Path $taskPacket 'root_validate.py') one $taskRow.path
    if ($LASTEXITCODE -ne 0) { throw 'Immediate source/archive physical proof failed.' }
    Remove-Item -LiteralPath $taskRow.path -Force
    $taskDeleted += [pscustomobject]@{path=$taskRow.path; bytes=$taskRow.bytes; sha256=$taskRow.sha256}
    [pscustomobject]@{status='deletion_in_progress';files=$taskDeleted} | ConvertTo-Json -Depth 6 | Set-Content -LiteralPath (Join-Path $taskPacket 'ROOT-DELETED-FILES.json') -Encoding UTF8
}
& $taskPython -B (Join-Path $taskPacket 'root_validate.py') post
if ($LASTEXITCODE -ne 0) { throw 'Postflight failed; retain exact journal and do not replay.' }
[pscustomobject]@{status='exact_files_deleted_postflight_passed';files=$taskDeleted} | ConvertTo-Json -Depth 6 | Set-Content -LiteralPath (Join-Path $taskPacket 'ROOT-DELETED-FILES.json') -Encoding UTF8
} catch {
    [pscustomobject]@{status='cleanup_failed_or_partial_do_not_replay';error=$_.Exception.Message;files=$taskDeleted} | ConvertTo-Json -Depth 6 | Set-Content -LiteralPath (Join-Path $taskPacket 'ROOT-DELETED-FILES.json') -Encoding UTF8
    throw
}
