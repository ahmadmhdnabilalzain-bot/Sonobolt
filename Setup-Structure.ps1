$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
if (-not (Test-Path '.venv\Scripts\python.exe')) { throw 'Run Setup.ps1 first.' }
$structureUvPath = Join-Path $env:USERPROFILE '.local\bin\uv.exe'
if (-not (Test-Path -LiteralPath $structureUvPath)) { throw 'Local uv runtime is missing. Run Setup.ps1.' }
& $structureUvPath pip install --python .venv\Scripts\python.exe torch==2.8.0 torchaudio==2.8.0 --index-url https://download.pytorch.org/whl/cpu
if ($LASTEXITCODE -ne 0) { throw 'CPU inference runtime installation failed.' }
& $structureUvPath pip install --python .venv\Scripts\python.exe all-in-one-infer==3.1.0 madmom-infer==0.2.0 demucs-infer==4.2.2
if ($LASTEXITCODE -ne 0) { throw 'Structure dependencies installation failed.' }
& .\.venv\Scripts\python.exe -m djai install-stem-model
if ($LASTEXITCODE -ne 0) { throw 'Stem model installation failed.' }
& .\.venv\Scripts\python.exe -m djai install-structure-model
if ($LASTEXITCODE -ne 0) { throw 'Structure model installation failed.' }
