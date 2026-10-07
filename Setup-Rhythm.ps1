$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
$djaiPython = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $djaiPython)) { throw 'Run Setup.ps1 first.' }
& $djaiPython -m ensurepip --upgrade
& $djaiPython -m pip install torch==2.8.0 torchaudio==2.8.0 --index-url https://download.pytorch.org/whl/cpu
if ($LASTEXITCODE -ne 0) { throw 'CPU runtime installation failed.' }
& $djaiPython -m pip install beat-this==1.1.0
if ($LASTEXITCODE -ne 0) { throw 'Beat model package installation failed.' }
& $djaiPython -m djai install-model
if ($LASTEXITCODE -ne 0) { throw 'Model download failed.' }
