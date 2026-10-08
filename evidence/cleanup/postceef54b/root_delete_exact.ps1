$ErrorActionPreference = 'Stop'
$taskRoot = 'C:\Users\Opera\Projects\DJAI'
$taskPacket = Join-Path $taskRoot '.runtime\cleanup-postceef54-compact-preparation'
$taskPython = 'C:\Users\Opera\AppData\Local\Python\pythoncore-3.14-64\python.exe'
if (Test-Path -LiteralPath (Join-Path $taskPacket 'ROOT-PREFLIGHT.json')) { throw 'One-use cleanup already started; do not replay.' }
& $taskPython -B (Join-Path $taskPacket 'root_validate.py') pre
if ($LASTEXITCODE -ne 0) { throw 'Fresh original-bound validation failed; no deletion authorized.' }
$taskAllow = Get-Content -LiteralPath (Join-Path $taskPacket 'DELETE-ALLOWLIST.json') -Raw | ConvertFrom-Json
$taskDeleted = @()
try {
foreach ($taskRow in $taskAllow.files) {
    $taskItem = Get-Item -LiteralPath $taskRow.path -Force
    $taskResolved = (Resolve-Path -LiteralPath $taskRow.path).ProviderPath
    $taskAllowedRoot = @($taskAllow.source_roots | Where-Object { $taskResolved.StartsWith($_ + '\', [StringComparison]::OrdinalIgnoreCase) })
    if ($taskAllowedRoot.Count -ne 1 -or $taskResolved -cne $taskRow.path -or $taskItem.PSIsContainer) { throw 'Unexpected deletion path.' }
    if (($taskItem.Attributes -band [IO.FileAttributes]::ReparsePoint) -ne 0) { throw 'Aliased deletion path.' }
    if ($taskItem.Length -ne $taskRow.bytes -or (Get-FileHash -LiteralPath $taskRow.path -Algorithm SHA256).Hash.ToLowerInvariant() -cne $taskRow.sha256) { throw 'Deletion bytes changed.' }
    & $taskPython -B (Join-Path $taskPacket 'root_validate.py') one $taskRow.path
    if ($LASTEXITCODE -ne 0) { throw 'Immediate original physical authority check failed.' }
    Remove-Item -LiteralPath $taskRow.path -Force
    $taskDeleted += [pscustomobject]@{path=$taskRow.path; bytes=$taskRow.bytes; sha256=$taskRow.sha256}
    [pscustomobject]@{status='deletion_in_progress'; files=$taskDeleted} | ConvertTo-Json -Depth 6 | Set-Content -LiteralPath (Join-Path $taskPacket 'ROOT-DELETED-FILES.json') -Encoding UTF8
}
& $taskPython -B (Join-Path $taskPacket 'root_validate.py') post
if ($LASTEXITCODE -ne 0) { throw 'Postflight failed; inspect exact cleanup journal.' }
[pscustomobject]@{status='exact_files_deleted_postflight_passed'; files=$taskDeleted} | ConvertTo-Json -Depth 6 | Set-Content -LiteralPath (Join-Path $taskPacket 'ROOT-DELETED-FILES.json') -Encoding UTF8
} catch {
    [pscustomobject]@{status='cleanup_failed_or_partial_do_not_replay'; error=$_.Exception.Message; files=$taskDeleted} | ConvertTo-Json -Depth 6 | Set-Content -LiteralPath (Join-Path $taskPacket 'ROOT-DELETED-FILES.json') -Encoding UTF8
    throw
}
