param([int]$MaximumSeconds = 3500)
$ErrorActionPreference = 'Stop'
Start-Sleep -Seconds $MaximumSeconds
& gh codespace stop -c djai-development-6v9g59vpxqjj25jg9
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
