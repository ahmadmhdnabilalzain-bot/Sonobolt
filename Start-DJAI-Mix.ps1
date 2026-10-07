$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
$djaiPython = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $djaiPython)) {
    throw 'Run Setup.ps1 to prepare the local DJAI environment.'
}
$env:PYTHONUTF8 = '1'
$env:PYTHONIOENCODING = 'utf-8'
$env:OMP_NUM_THREADS = '2'
$env:MKL_NUM_THREADS = '2'
$env:OPENBLAS_NUM_THREADS = '2'
Start-Process -FilePath $djaiPython -ArgumentList '-m', 'djai.mix_gui' -WorkingDirectory $PSScriptRoot -WindowStyle Hidden
