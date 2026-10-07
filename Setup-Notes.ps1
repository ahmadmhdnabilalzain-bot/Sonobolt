$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
if (-not (Test-Path '.venv\Scripts\python.exe')) { throw 'Run Setup.ps1 first.' }
$notesUvPath = Join-Path $env:USERPROFILE '.local\bin\uv.exe'
if (-not (Test-Path -LiteralPath $notesUvPath)) { throw 'Local uv runtime is missing. Run Setup.ps1.' }
& $notesUvPath pip install --python .venv\Scripts\python.exe onnxruntime==1.30.0 soxr==1.1.0
if ($LASTEXITCODE -ne 0) { throw 'Note runtime installation failed.' }
& .\.venv\Scripts\python.exe -m djai install-basic-pitch
if ($LASTEXITCODE -ne 0) { throw 'Note model installation failed.' }
