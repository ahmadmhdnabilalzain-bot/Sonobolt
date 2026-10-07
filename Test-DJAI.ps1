$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
$testTempPath = Join-Path $PSScriptRoot '.runtime\temp'
New-Item -ItemType Directory -Path $testTempPath -Force | Out-Null
$env:TEMP = $testTempPath
$env:TMP = $testTempPath
$env:PYTHONUTF8 = '1'
$env:OMP_NUM_THREADS = '4'
$env:OPENBLAS_NUM_THREADS = '4'
& .\.venv\Scripts\python.exe -m pytest -q
exit $LASTEXITCODE
